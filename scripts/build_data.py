"""Converte i CSV dello scraper (formato BigDataBall) nei tre file dell'app.

    python scripts/build_data.py --raw raw --out data

ATTENZIONE: i nomi delle colonne dello scraper non sono stati verificati da chi ha scritto questo
script (non era raggiungibile il sito LBA). Per questo lo script:
  * cerca ogni colonna con piu' nomi possibili (vedi ALIASES),
  * stampa un rapporto di cosa ha trovato,
  * si ferma con un messaggio chiaro se manca qualcosa di essenziale.
Se qualcosa non torna, basta incollare l'intestazione (prima riga) dei CSV dello scraper per correggere ALIASES.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lba import schema as S  # noqa: E402

ALIASES = {
    # --- comuni
    "game_id": ["game_id", "gameid", "game", "match_id", "id_partita", "gamecode", "game_code"],
    "date": ["date", "game_date", "data", "datetime"],
    "round": ["round", "turno", "giornata", "matchday", "week"],
    "team": ["team", "squadra", "team_name", "teamname"],
    "player": ["player", "player_name", "giocatore", "name", "playername"],
    "home_team": ["home_team", "home", "hometeam", "squadra_casa"],
    "away_team": ["away_team", "away", "awayteam", "squadra_trasferta"],
    "home_score": ["home_score", "homescore", "pts_home", "punti_casa"],
    "away_score": ["away_score", "awayscore", "pts_away", "punti_trasferta"],
    # --- box score
    "starter": ["starter", "starters", "gs", "is_starter", "titolare"],
    "min": ["min", "minutes", "mp", "minuti", "mins"],
    "pts": ["pts", "points", "punti", "pt"],
    "fg2m": ["fg2m", "p2m", "2pm", "t2m", "2ptm"], "fg2a": ["fg2a", "p2a", "2pa", "t2a", "2pta"],
    "fg3m": ["fg3m", "p3m", "3pm", "t3m", "3ptm"], "fg3a": ["fg3a", "p3a", "3pa", "t3a", "3pta"],
    "ftm": ["ftm", "tlm", "ft_made"], "fta": ["fta", "tla", "ft_att"],
    "oreb": ["oreb", "orb", "off_reb", "ro"], "dreb": ["dreb", "drb", "def_reb", "rd"],
    "ast": ["ast", "assists", "assist", "as"], "tov": ["tov", "to", "turnovers", "pp"],
    "stl": ["stl", "steals", "ru"], "blk": ["blk", "blocks", "st"],
    "pf": ["pf", "fouls", "falli", "fo"], "fd": ["fd", "fouls_drawn", "fs"], "blka": ["blka", "blocks_against", "stsub"],
    "pm": ["pm", "plus_minus", "+/-"],
    # --- play-by-play
    "period": ["period", "quarter", "periodo", "qtr"],
    "clock": ["clock", "remaining_time", "time_remaining", "time", "game_clock", "tempo"],
    "event": ["event", "event_type", "action", "action_type", "evento"],
    "result": ["result", "outcome", "esito"],
    "points": ["points", "pts", "punti"],
    "shot_type": ["shot_type", "type", "tipo_tiro"],
    "x": ["converted_x", "x", "shot_x", "coord_x", "original_x"], "y": ["converted_y", "y", "shot_y", "coord_y", "original_y"],
    "assist": ["assist", "assist_player", "assistant"], "block": ["block", "block_player", "blocker"],
    "steal": ["steal", "steal_player", "stealer"], "reb_type": ["reb_type", "rebound_type", "reboundtype"],
    "entered": ["entered", "sub_in", "in", "player_in"], "left": ["left", "sub_out", "out", "player_out"],
}


def pick(df, canon, required=True, label=""):
    low = {c.lower().strip(): c for c in df.columns}
    for a in ALIASES.get(canon, [canon]):
        if a.lower() in low:
            return low[a.lower()]
    if required:
        raise SystemExit(f"[ERRORE] {label}: non trovo la colonna '{canon}'. Colonne presenti: {list(df.columns)}")
    return None


def rename(df, canons, required, label):
    m = {}
    for c in canons:
        found = pick(df, c, c in required, label)
        if found:
            m[found] = c
    print(f"  {label}: " + ", ".join(f"{v}<-{k}" for k, v in m.items()))
    return df.rename(columns=m)


def to_seconds(v):
    """'0:08:32', '08:32', '512' -> secondi rimasti nel periodo."""
    if pd.isna(v):
        return None
    s = str(v).strip()
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    parts = [float(x) for x in s.split(":")]
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec


def map_event(raw, result):
    e = str(raw).lower()
    if "free" in e or e in ("ft", "tl"):
        return "ft"
    if "sub" in e or "sostit" in e:
        return "sub"
    if "reb" in e:
        return "rebound"
    if "turn" in e or "palla persa" in e or e in ("to", "pp"):
        return "turnover"
    if "foul" in e or "fall" in e:
        return "foul"
    if "time" in e:
        return "timeout"
    if "shot" in e or "miss" in e or "make" in e or "made" in e or "2pt" in e or "3pt" in e or "tiro" in e:
        return "shot"
    return "other"


def assign_rounds(games):
    """Se lo scraper non da' il turno: lo stima contando le partite di ciascuna squadra."""
    games = games.sort_values(["date", "game_id"]).copy()
    cnt, rounds = {}, []
    for _, r in games.iterrows():
        a, b = cnt.get(r["home_team"], 0) + 1, cnt.get(r["away_team"], 0) + 1
        cnt[r["home_team"]], cnt[r["away_team"]] = a, b
        rounds.append(max(a, b))
    games["round"] = rounds
    return games


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, help="cartella con i CSV dello scraper")
    ap.add_argument("--out", default=str(ROOT / "data"))
    a = ap.parse_args()
    raw, out = Path(a.raw), Path(a.out)
    files = sorted(raw.rglob("*.csv"))
    if not files:
        raise SystemExit(f"[ERRORE] nessun CSV in {raw}")
    print("File trovati:", [f.name for f in files])
    box_f = [f for f in files if "box" in f.name.lower()]
    pbp_f = [f for f in files if re.search(r"pbp|play", f.name.lower())]
    if not box_f:
        raise SystemExit("[ERRORE] non trovo il file dei box score (nome con 'box').")
    box = pd.concat([pd.read_csv(f) for f in box_f], ignore_index=True)
    box = rename(box, S.BOX_COLS + ["fd", "blka", "pm", "date", "round", "home_team", "away_team", "home_score", "away_score"],
                 {"game_id", "team", "player", "pts"}, "box")
    for c in S.BOX_COLS:
        if c not in box.columns:
            box[c] = 0
    if box["min"].astype(str).str.contains(":").any():
        box["min"] = box["min"].map(lambda v: (to_seconds(v) or 0) / 60)
    box = box[~box["player"].astype(str).str.lower().isin(["total", "totale", "team", "squadra"])]

    pbp = None
    if pbp_f:
        pbp = pd.concat([pd.read_csv(f) for f in pbp_f], ignore_index=True)
        pbp = rename(pbp, S.PBP_COLS + ["date", "home_team", "away_team"] + S.LINEUP_HOME + S.LINEUP_AWAY,
                     {"game_id", "period", "clock", "event"}, "pbp")
        pbp["clock"] = pbp["clock"].map(to_seconds)
        res = pbp["result"] if "result" in pbp.columns else pd.Series("", index=pbp.index)
        raw_ev = pbp["event"].copy()
        pbp["event"] = [map_event(e, r) for e, r in zip(raw_ev, res)]
        if "result" not in pbp.columns:
            pbp["result"] = ["made" if "mad" in str(e).lower() or "make" in str(e).lower() else ("missed" if "miss" in str(e).lower() else "") for e in raw_ev]
        pbp["result"] = pbp["result"].fillna("").astype(str).str.lower().map(lambda r: "made" if r in ("made", "make", "segnato", "1") else ("missed" if r in ("missed", "miss", "sbagliato", "0") else ""))
        if "shot_type" in pbp.columns:
            pbp["shot_type"] = pbp["shot_type"].fillna("").astype(str).str.lower().map(lambda t: "3pt" if "3" in t else ("2pt" if "2" in t else ""))
        print("  pbp eventi:", pbp["event"].value_counts().to_dict())

    # --- partite
    cols = ["game_id", "date", "round", "home_team", "away_team", "home_score", "away_score"]
    if all(c in box.columns for c in cols[3:]) and box["home_team"].notna().any():
        games = box[[c for c in cols if c in box.columns]].drop_duplicates("game_id")
    else:
        games = None
    if games is None:
        # ricostruzione: squadra con piu' punti = vincente; casa/trasferta dal pbp se disponibile
        tp = box.groupby(["game_id", "team"], as_index=False)["pts"].sum()
        rows = []
        for gid, g in tp.groupby("game_id"):
            if len(g) != 2:
                continue
            g = g.reset_index(drop=True)
            home, away = (0, 1)
            if pbp is not None and "home_team" in pbp.columns:
                h = pbp.loc[pbp["game_id"] == gid, "home_team"].dropna()
                if len(h) and h.iloc[0] in set(g["team"]):
                    home = int(g.index[g["team"] == h.iloc[0]][0]); away = 1 - home
            rows.append(dict(game_id=gid, home_team=g.loc[home, "team"], away_team=g.loc[away, "team"],
                             home_score=g.loc[home, "pts"], away_score=g.loc[away, "pts"]))
        games = pd.DataFrame(rows)
        dates = box.drop_duplicates("game_id").set_index("game_id")["date"] if "date" in box.columns else pd.Series(dtype=object)
        games["date"] = games["game_id"].map(dates)
        if "round" in box.columns:
            games["round"] = games["game_id"].map(box.drop_duplicates("game_id").set_index("game_id")["round"])
        if pbp is None or "home_team" not in pbp.columns:
            print("  [avviso] casa/trasferta non indicate: la prima squadra di ogni partita e' trattata come casa")
    games["date"] = pd.to_datetime(games["date"], errors="coerce")
    if "round" not in games.columns or games["round"].isna().all():
        games = assign_rounds(games)
        print("  [avviso] turno stimato contando le partite giocate da ciascuna squadra")

    # --- scrittura
    out.mkdir(parents=True, exist_ok=True)
    games[cols].to_csv(out / "games.csv", index=False)
    box[S.BOX_COLS + [c for c in ("fd", "blka", "pm") if c in box.columns]].to_csv(out / "boxscores.csv", index=False)
    if pbp is not None:
        keep = [c for c in S.PBP_COLS + S.LINEUP_HOME + S.LINEUP_AWAY if c in pbp.columns]
        pbp[keep].to_csv(out / "pbp.csv", index=False)
    cfg_fp = out / "config.json"
    cfg = json.loads(cfg_fp.read_text()) if cfg_fp.exists() else {}
    cfg["updated_at"] = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    cfg_fp.write_text(json.dumps(cfg, indent=2))
    print(f"OK: {len(games)} partite, {len(box)} righe box" + (f", {len(pbp)} eventi pbp" if pbp is not None else ""))


if __name__ == "__main__":
    main()
