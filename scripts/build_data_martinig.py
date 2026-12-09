"""Converte i CSV del dataset pubblico martinig94/lba-2627-data nei file dell'app.

    python scripts/build_data_martinig.py --src raw --out data

--src deve contenere games.csv, box_scores.csv, pbp.csv (e, se c'e', starter_overrides.csv).
Scrive in --out: games.csv, boxscores.csv, pbp.csv, config.json.

Coordinate: il dataset le da' in 0-100 (percentuale del campo intero: x lungo, y largo, canestri
a x~5 e x~95). Il file pbp.csv esce con le coordinate GREZZE; la calibrazione (scambio assi e
ripiegamento del campo) e' in config.json -> "xy" e viene applicata dall'app.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lba import schema as S  # noqa: E402

TEAM_ROW = S.TEAM_ROW
XY_CFG = dict(swap=True, x_min=0, x_max=100, y_min=0, y_max=100, flip_x=False, flip_y=False, fold=True)


def full_name(first, last):
    f = first.fillna("").astype(str).str.strip()
    l = last.fillna("").astype(str).str.strip()
    return (f + " " + l).str.strip()


def build_games(g):
    g = g[g["game_status"] == 2].copy()
    out = pd.DataFrame({
        "game_id": g["game_id"].astype(int),
        "round": g["round"].astype(int),
        "date": pd.to_datetime(g["match_datetime"], utc=True, errors="coerce").dt.strftime("%Y-%m-%d"),
        "home_team": g["home_team"], "away_team": g["away_team"],
        "home_score": g["home_score"].astype(int), "away_score": g["away_score"].astype(int),
    })
    return out.sort_values(["round", "date", "game_id"]).reset_index(drop=True)


def build_box(b, gids, overrides=None):
    b_all = b
    b = b[(b["row_type"] == "player") & b["game_id"].isin(gids)].copy()
    b["player"] = full_name(b["player_name"], b["player_surname"]).str.title()
    mins = b["sec"].fillna(b["min"] * 60) / 60.0
    out = pd.DataFrame({
        "game_id": b["game_id"].astype(int), "team": b["team"], "player": b["player"],
        "starter": b["starter"].fillna(0).astype(int), "min": mins.round(2),
    })
    for c in ["pts", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "ast", "tov", "stl", "blk", "pf"]:
        out[c] = b[c].fillna(0).astype(int).values
    out["fd"] = b["pf_drawn"].fillna(0).astype(int).values
    out["blka"] = b["blk_against"].fillna(0).astype(int).values
    out["pm"] = b["plus_minus"].values
    out["_pid"] = b["player_id"].values
    out["_sur"] = b["player_surname"].str.strip().str.upper().values
    if overrides is not None and len(overrides):
        for _, r in overrides.iterrows():
            m = (out["game_id"] == r["game_id"]) & (out["_sur"] == str(r["player_surname"]).strip().upper())
            out.loc[m, "starter"] = int(r["starter"])
    out = out[out["min"] > 0]
    # riga "squadra": rimbalzi/palle perse di squadra, che non sono nelle righe dei giocatori
    t = b_all[(b_all["row_type"] == "team") & b_all["game_id"].isin(gids)]
    trow = pd.DataFrame({"game_id": t["game_id"].astype(int), "team": t["team"], "player": TEAM_ROW,
                         "starter": 0, "min": 0.0})
    for c in ["pts", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "ast", "tov", "stl", "blk", "pf"]:
        trow[c] = t[c].fillna(0).astype(int).values
    trow["fd"] = t["pf_drawn"].fillna(0).astype(int).values
    trow["blka"] = t["blk_against"].fillna(0).astype(int).values
    trow["pm"] = np.nan
    trow["_pid"] = np.nan
    trow["_sur"] = ""
    return pd.concat([out, trow], ignore_index=True)


def clock_seconds(s):
    mm = s.astype(str).str.extract(r"(\d+):(\d+)").astype(float)
    return mm[0] * 60 + mm[1]


def build_pbp(p, gids, idname):
    p = p[p["game_id"].isin(gids)].copy().sort_values(["game_id", "seq"])
    ev = p["event"].fillna("")
    p["player"] = p["player_id"].map(idname)
    fb = full_name(p["player_name"], p["player_surname"]).str.title()
    p["player"] = p["player"].fillna(fb.replace("", np.nan))

    def linked(event_name):
        """(game_id, linked_seq) -> nome del giocatore della riga collegata."""
        r = p[ev == event_name].dropna(subset=["linked_seq"])
        return {(a, int(b)): c for a, b, c in zip(r["game_id"], r["linked_seq"], r["player"])}

    assist, block, steal = linked("Assist"), linked("Stoppata"), linked("Palla recuperata")

    clk = clock_seconds(p["clock"])
    p["_clk"] = clk
    # --- tiri, tiri liberi, rimbalzi, perse, falli, timeout
    def mk(sel, **kw):
        d = p[sel]
        out = pd.DataFrame({
            "game_id": d["game_id"], "period": d["period"].astype(int), "clock": d["_clk"], "team": d["team"],
            "player": d["player"], "home_score": d["score_home"], "away_score": d["score_away"],
            "_seq": d["seq"],
        })
        for k, v in kw.items():
            out[k] = v(d) if callable(v) else v
        return out

    shots = mk(ev.str.contains(r"^[23] punti"), event="shot",
               result=lambda d: np.where(d["event"].str.contains("segnato"), "made", "missed"),
               points=lambda d: np.where(d["event"].str.contains("segnato"), d["event"].str[0].astype(int), 0),
               shot_type=lambda d: np.where(d["event"].str[0] == "3", "3pt", "2pt"),
               x=lambda d: d["x"], y=lambda d: d["y"])
    shots["assist"] = [assist.get((g, s), "") for g, s in zip(shots["game_id"], shots["_seq"])]
    shots["block"] = [block.get((g, s), "") for g, s in zip(shots["game_id"], shots["_seq"])]
    fts = mk(ev.str.startswith("Tiro libero"), event="ft",
             result=lambda d: np.where(d["event"].str.contains("segnato"), "made", "missed"),
             points=lambda d: np.where(d["event"].str.contains("segnato"), 1, 0))
    rebs = mk(ev.str.startswith("Rimbalz"), event="rebound",
              reb_type=lambda d: np.where(d["event"].str.contains("offensiv"), "off", "def"))
    tovs = mk(ev.isin(["Palla persa", "Palle perse di squadra"]), event="turnover")
    tovs["steal"] = [steal.get((g, s), "") for g, s in zip(tovs["game_id"], tovs["_seq"])]
    fouls = mk(ev == "Fallo commesso", event="foul")
    tos = mk(ev == "Time Out", event="timeout")

    # --- sostituzioni: una riga per coppia Ingresso/Uscita
    ing = p[ev == "Ingresso"][["game_id", "seq", "period", "_clk", "team", "player", "score_home", "score_away", "linked_seq"]]
    usc = p[ev == "Uscita"][["game_id", "seq", "player", "linked_seq"]]
    usc_by_link = {(a, int(b)): c for a, b, c in zip(usc["game_id"], usc["linked_seq"], usc["player"]) if pd.notna(b)}
    usc_by_seq = {(a, int(b)): c for a, b, c in zip(usc["game_id"], usc["seq"], usc["player"])}
    left = []
    for r in ing.itertuples():
        k = (r.game_id, int(r.seq))
        who = usc_by_link.get(k)
        if who is None and pd.notna(r.linked_seq):
            who = usc_by_seq.get((r.game_id, int(r.linked_seq)))
        left.append(who if who is not None else "")
    subs = pd.DataFrame({
        "game_id": ing["game_id"], "period": ing["period"].astype(int), "clock": ing["_clk"], "team": ing["team"],
        "player": None, "event": "sub", "entered": ing["player"], "left": left,
        "home_score": ing["score_home"], "away_score": ing["score_away"], "_seq": ing["seq"],
    })

    allp = pd.concat([shots, fts, rebs, tovs, fouls, tos, subs], ignore_index=True)
    allp = allp.sort_values(["game_id", "_seq"], kind="stable").reset_index(drop=True)
    for c in S.PBP_COLS:
        if c not in allp.columns:
            allp[c] = None
    allp["points"] = allp["points"].fillna(0).astype(int)
    allp["game_id"] = allp["game_id"].astype(int)
    return allp[S.PBP_COLS]


def drop_inconsistent_pbp(pbp, games):
    """Scarta il play-by-play delle partite in cui i punti non tornano col risultato finale
    (eventi mancanti): il box score di quelle partite resta."""
    pts = pbp.groupby(["game_id", "team"])["points"].sum()
    bad = []
    for r in games.itertuples():
        if pts.get((r.game_id, r.home_team), -1) != r.home_score or pts.get((r.game_id, r.away_team), -1) != r.away_score:
            bad.append(r.game_id)
    if bad:
        print("PBP scartato (punti incoerenti):", bad)
    return pbp[~pbp["game_id"].isin(bad)].reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    src, out = Path(a.src), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    games = build_games(pd.read_csv(src / "games.csv"))
    gids = set(games["game_id"])
    ov = pd.read_csv(src / "starter_overrides.csv") if (src / "starter_overrides.csv").exists() else None
    box_raw = pd.read_csv(src / "box_scores.csv")
    box = build_box(box_raw, gids, ov)
    pl = box[box["player"] != TEAM_ROW].drop_duplicates("_pid")
    idname = dict(zip(pl["_pid"], pl["player"]))
    pbp = build_pbp(pd.read_csv(src / "pbp.csv"), gids, idname)
    box = box.drop(columns=["_pid", "_sur"])
    pbp = drop_inconsistent_pbp(pbp, games)
    # tieni solo le partite con box e pbp coerenti
    games = games[games["game_id"].isin(set(box["game_id"]))].reset_index(drop=True)
    games.to_csv(out / "games.csv", index=False)
    box.to_csv(out / "boxscores.csv", index=False)
    pbp.to_csv(out / "pbp.csv", index=False)
    cfg_path = out / "config.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}
    cfg["xy"] = XY_CFG
    cfg["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    cfg["source"] = "martinig94/lba-2627-data"
    cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))
    print(f"partite {len(games)} | righe box {len(box)} | righe pbp {len(pbp)} | turni {games['round'].min()}-{games['round'].max()}")


if __name__ == "__main__":
    main()
