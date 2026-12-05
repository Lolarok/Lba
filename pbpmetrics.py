"""Metriche costruite dal play-by-play: tiri, possessi, quintetti, on/off, clutch, parziali."""
import itertools

import numpy as np
import pandas as pd

from . import config as C
from . import shots as SH
from .schema import LINEUP_AWAY, LINEUP_HOME


# ------------------------------------------------------------------ preparazione
def period_start(p):
    p = np.asarray(p)
    return np.where(p <= 4, C.PERIOD_SEC * (p - 1), 4 * C.PERIOD_SEC + C.OT_SEC * (p - 5))


def period_len(p):
    return np.where(np.asarray(p) <= 4, C.PERIOD_SEC, C.OT_SEC)


def prepare_pbp(pbp: pd.DataFrame, games: pd.DataFrame, box: pd.DataFrame, xy_cfg=None):
    """Aggiunge tempo trascorso, squadra casa/trasferta, coordinate normalizzate e quintetti."""
    p = pbp.copy()
    p["_ord"] = np.arange(len(p))
    p["period"] = p["period"].fillna(1).astype(int)
    p["t"] = period_start(p["period"]) + period_len(p["period"]) - p["clock"].fillna(0)
    p = p.sort_values(["game_id", "t", "_ord"], kind="stable").reset_index(drop=True)
    g = games.set_index("game_id")
    p["home_team"] = p["game_id"].map(g["home_team"])
    p["away_team"] = p["game_id"].map(g["away_team"])
    p["side"] = np.where(p["team"] == p["home_team"], "H", np.where(p["team"] == p["away_team"], "A", ""))
    mask = p["x"].notna() & p["y"].notna()
    nx, ny = SH.normalize_xy(p.loc[mask, "x"], p.loc[mask, "y"], xy_cfg)
    p.loc[mask, "x"], p.loc[mask, "y"] = nx, ny
    has_lineups = all(c in p.columns for c in LINEUP_HOME + LINEUP_AWAY) and p[LINEUP_HOME[0]].notna().mean() > 0.9
    if not has_lineups:
        p = reconstruct_lineups(p, box)
    for c in LINEUP_HOME + LINEUP_AWAY:
        p[c] = p[c].fillna("").astype(str)
    p["hkey"] = p[LINEUP_HOME].apply(lambda r: "|".join(sorted(r)), axis=1)
    p["akey"] = p[LINEUP_AWAY].apply(lambda r: "|".join(sorted(r)), axis=1)
    nxt = p.groupby(["game_id", "period"])["t"].shift(-1)
    pend = period_start(p["period"]) + period_len(p["period"])
    p["dt"] = (nxt.fillna(pd.Series(pend, index=p.index)) - p["t"]).clip(lower=0)
    # il tempo tra l'inizio del periodo e il primo evento va al quintetto della prima riga
    first = ~p.duplicated(["game_id", "period"])
    p.loc[first, "dt"] += (p.loc[first, "t"] - period_start(p.loc[first, "period"])).clip(lower=0)
    return p


def reconstruct_lineups(p: pd.DataFrame, box: pd.DataFrame) -> pd.DataFrame:
    """Ricostruisce i 5 in campo dalle sostituzioni, partendo dai titolari del box score."""
    starters = box[box["starter"] > 0].groupby(["game_id", "team"])["player"].apply(list).to_dict()
    cols = {c: [] for c in LINEUP_HOME + LINEUP_AWAY}
    for gid, gdf in p.groupby("game_id", sort=False):
        h, a = gdf["home_team"].iloc[0], gdf["away_team"].iloc[0]
        cur = {"H": list(starters.get((gid, h), [])), "A": list(starters.get((gid, a), []))}
        for _, r in gdf[["side", "event", "entered", "left"]].iterrows():
            if r["event"] == "sub" and r["side"] in cur:
                lst = cur[r["side"]]
                if r["left"] in lst:
                    lst[lst.index(r["left"])] = r["entered"]
                elif r["entered"] not in lst and len(lst) < 5:
                    lst.append(r["entered"])
            for i in range(5):
                cols[LINEUP_HOME[i]].append(cur["H"][i] if i < len(cur["H"]) else "")
                cols[LINEUP_AWAY[i]].append(cur["A"][i] if i < len(cur["A"]) else "")
    for c, v in cols.items():
        p[c] = v
    return p


# ------------------------------------------------------------------ tiri
def shots_table(p: pd.DataFrame) -> pd.DataFrame:
    s = p[(p["event"] == "shot") & p["result"].isin(["made", "missed"])].copy()
    s["made"] = (s["result"] == "made").astype(int)
    s["opp"] = np.where(s["side"] == "H", s["away_team"], s["home_team"])
    s["assisted"] = (s["assist"] != "").astype(int)
    s["blocked"] = (s["block"] != "").astype(int)
    has_xy = s["x"].notna() & s["y"].notna()
    s["zone"] = None
    s.loc[has_xy, "zone"] = SH.classify_zone(s.loc[has_xy, "x"], s.loc[has_xy, "y"], s.loc[has_xy, "shot_type"])
    margin = np.where(s["side"] == "H", s["home_score"] - s["away_score"], s["away_score"] - s["home_score"])
    s["margin"] = margin
    s["clutch"] = clutch_flag(s["period"], s["clock"], s["home_score"] - s["away_score"]).astype(int)
    return s.reset_index(drop=True)


def clutch_flag(period, clock, diff):
    return (np.asarray(period) >= 4) & (np.asarray(clock) <= C.CLUTCH_SEC) & (np.abs(np.asarray(diff)) <= C.CLUTCH_MARGIN)


def player_shot_metrics(shots: pd.DataFrame, table: pd.DataFrame, box_adv: pd.DataFrame) -> pd.DataFrame:
    s = SH.add_expected(shots[shots["zone"].notna()], table)
    rows = []
    for (pl, tm), d in s.groupby(["player", "team"]):
        rows.append({"player": pl, "team": tm, **SH.summarize_shots(d)})
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    m = box_adv[["player", "team", "min", "fta"]].merge(out[["player", "team", "rim_share", "shots"]], on=["player", "team"], how="left")
    rim_att = m["rim_share"] / 100 * m["shots"]
    m["rim_ft_40"] = C.GAME_MIN * (rim_att + C.FT_FACTOR * m["fta"]) / m["min"]
    return out.merge(m[["player", "team", "rim_ft_40"]], on=["player", "team"], how="left")


def team_shot_metrics(shots: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    s = SH.add_expected(shots[shots["zone"].notna()], table)
    off = pd.DataFrame([{"team": t, **SH.summarize_shots(d)} for t, d in s.groupby("team")]).set_index("team")
    dfn = pd.DataFrame([{"team": t, **SH.summarize_shots(d)} for t, d in s.groupby("opp")]).set_index("team")
    off = off.add_prefix("off_")
    dfn = dfn.add_prefix("def_")
    return off.join(dfn).reset_index()


# ------------------------------------------------------------------ possessi
def possessions(p: pd.DataFrame) -> pd.DataFrame:
    """Segmenta le partite in possessi (squadra in attacco, durata, esito, punti)."""
    out = []
    ev_keep = {"shot", "ft", "rebound", "turnover"}
    q = p[p["event"].isin(ev_keep)]
    cols = ["game_id", "period", "t", "clock", "team", "side", "event", "result", "points", "reb_type",
            "steal", "home_score", "away_score", "home_team", "away_team"]
    for gid, g in q[cols].groupby("game_id", sort=False):
        rows = g.to_dict("records")
        home, away = rows[0]["home_team"], rows[0]["away_team"]
        cur, next_start, last_period, prev_score = None, None, None, (0, 0)

        def other(t):
            return away if t == home else home

        def close(end_type, t):
            nonlocal cur, next_start
            if cur is None:
                return
            cur.update(end_t=t, end_type=end_type, duration=max(0.0, t - cur["start_t"]))
            out.append(cur)
            cur = None

        def open_(team, start_t, start_type, period, score_before):
            off_is_home = team == home
            diff = score_before[0] - score_before[1]
            return dict(game_id=gid, period=period, team=team, opp=other(team), home=int(off_is_home),
                        start_t=start_t, start_type=start_type, points=0, pts_2nd=0, fga=0, fta=0, orb=0,
                        first_shot_t=np.nan, margin_start=diff if off_is_home else -diff,
                        start_clock=C.PERIOD_SEC - (start_t - period_start(period)) if period <= 4 else
                        C.OT_SEC - (start_t - period_start(period)))

        for i, r in enumerate(rows):
            if r["period"] != last_period:
                close("period_end", float(period_start(r["period"])) if last_period is None else
                      float(period_start(last_period) + period_len(last_period)))
                next_start = (float(period_start(r["period"])), "period", None)
                last_period = r["period"]
            e, team = r["event"], r["team"]
            if e == "rebound" and r["reb_type"] == "def":
                close("dreb", r["t"])
                cur = open_(team, r["t"], "dreb", r["period"], prev_score)
                continue
            if e == "rebound":                       # rimbalzo offensivo: il possesso continua
                if cur is None or cur["team"] != team:
                    close("other", r["t"])
                    cur = open_(team, r["t"], "unknown", r["period"], prev_score)
                cur["orb"] += 1
                continue
            if cur is None or cur["team"] != team:
                close("other", r["t"])
                st = next_start if next_start and next_start[2] in (None, team) else (r["t"], "unknown", None)
                cur = open_(team, st[0], st[1], r["period"], prev_score)
            if e == "shot":
                cur["fga"] += 1
                if np.isnan(cur["first_shot_t"]):
                    cur["first_shot_t"] = r["t"]
                cur["points"] += r["points"]
                cur["pts_2nd"] += r["points"] if cur["orb"] > 0 else 0
                if r["result"] == "made":
                    nxt = rows[i + 1] if i + 1 < len(rows) else None
                    and_one = nxt is not None and nxt["event"] == "ft" and nxt["team"] == team and nxt["t"] == r["t"]
                    if not and_one:
                        close("made", r["t"])
                        next_start = (r["t"], "made", other(team))
            elif e == "ft":
                cur["fta"] += 1
                if np.isnan(cur["first_shot_t"]):
                    cur["first_shot_t"] = r["t"]
                cur["points"] += r["points"]
                cur["pts_2nd"] += r["points"] if cur["orb"] > 0 else 0
                nxt = rows[i + 1] if i + 1 < len(rows) else None
                trip_over = nxt is None or nxt["event"] != "ft" or nxt["team"] != team
                if trip_over and r["result"] == "made":
                    close("made_ft", r["t"])
                    next_start = (r["t"], "made", other(team))
            elif e == "turnover":
                close("tov", r["t"])
                next_start = (r["t"], "stl" if r["steal"] else "tov", other(team))
            prev_score = (r["home_score"], r["away_score"])
        close("game_end", rows[-1]["t"])
    ps = pd.DataFrame(out)
    if ps.empty:
        return ps
    ps["early"] = ((ps["first_shot_t"] - ps["start_t"]) <= C.EARLY_OFFENSE_SEC).astype(int)
    ps["clutch"] = ((ps["period"] >= 4) & (ps["start_clock"] <= C.CLUTCH_SEC) &
                    (ps["margin_start"].abs() <= C.CLUTCH_MARGIN)).astype(int)
    return ps


def team_possession_metrics(ps: pd.DataFrame, games_played: pd.Series) -> pd.DataFrame:
    if ps.empty:
        return pd.DataFrame()
    ps = ps[ps["end_type"] != "other"]
    o = ps.groupby("team")
    d = ps.groupby("opp")
    gp = games_played
    res = pd.DataFrame(index=gp.index)
    res["poss_n"] = o.size()
    res["ppp"] = o["points"].sum() / o.size()
    res["opp_ppp"] = d["points"].sum() / d.size()
    res["avg_poss_sec"] = o["duration"].mean()
    res["early_rate"] = 100 * o["early"].mean()
    res["opp_early_rate"] = 100 * d["early"].mean()
    e = ps[ps["early"] == 1].groupby("team")
    res["early_ppp"] = e["points"].sum() / e.size()
    h = ps[ps["early"] == 0].groupby("team")
    res["halfcourt_ppp"] = h["points"].sum() / h.size()
    tov = ps[ps["start_type"].isin(["tov", "stl"])]
    res["pts_off_tov_pg"] = tov.groupby("team")["points"].sum() / gp
    res["opp_pts_off_tov_pg"] = tov.groupby("opp")["points"].sum() / gp
    res["pts_2nd_pg"] = ps.groupby("team")["pts_2nd"].sum() / gp
    res["opp_pts_2nd_pg"] = ps.groupby("opp")["pts_2nd"].sum() / gp
    dr = ps[ps["start_type"] == "dreb"].groupby("team")
    res["ppp_after_dreb"] = dr["points"].sum() / dr.size()
    mk = ps[ps["start_type"] == "made"].groupby("team")
    res["ppp_after_made"] = mk["points"].sum() / mk.size()
    # clutch
    c = ps[ps["clutch"] == 1]
    co, cd = c.groupby("team"), c.groupby("opp")
    res["clutch_poss"] = co.size()
    res["clutch_ortg"] = 100 * co["points"].sum() / co.size()
    res["clutch_drtg"] = 100 * cd["points"].sum() / cd.size()
    res["clutch_net"] = res["clutch_ortg"] - res["clutch_drtg"]
    return res.reset_index().rename(columns={"index": "team"})


def clutch_games(p: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Partite che hanno avuto uno scarto <=5 negli ultimi 5': record per squadra."""
    q = p[(p["period"] >= 4) & (p["clock"] <= C.CLUTCH_SEC)]
    close = q.assign(c=(q["home_score"] - q["away_score"]).abs() <= C.CLUTCH_MARGIN).groupby("game_id")["c"].any()
    g = games[games["game_id"].isin(close[close].index)]
    rows = []
    for _, r in g.iterrows():
        rows.append((r["home_team"], int(r["home_score"] > r["away_score"])))
        rows.append((r["away_team"], int(r["away_score"] > r["home_score"])))
    if not rows:
        return pd.DataFrame(columns=["team", "clutch_w", "clutch_l"])
    t = pd.DataFrame(rows, columns=["team", "w"]).groupby("team")["w"].agg(["sum", "count"])
    return pd.DataFrame({"team": t.index, "clutch_w": t["sum"].values, "clutch_l": (t["count"] - t["sum"]).values})


def runs_table(p: pd.DataFrame) -> pd.DataFrame:
    """Parziali: serie massima di punti consecutivi segnati/subiti per squadra e partita."""
    sc = p[p["points"] > 0][["game_id", "side", "team", "points", "home_team", "away_team"]]
    rows = []
    for gid, g in sc.groupby("game_id", sort=False):
        home, away = g["home_team"].iloc[0], g["away_team"].iloc[0]
        best = {home: 0, away: 0}
        cur_team, cur = None, 0
        for team, pts in zip(g["team"], g["points"]):
            if team == cur_team:
                cur += pts
            else:
                cur_team, cur = team, pts
            best[team] = max(best[team], cur)
        rows += [dict(game_id=gid, team=home, run_for=best[home], run_against=best[away]),
                 dict(game_id=gid, team=away, run_for=best[away], run_against=best[home])]
    r = pd.DataFrame(rows)
    return r.groupby("team")[["run_for", "run_against"]].mean().reset_index() if not r.empty else r


def period_margins(p: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Margine medio per quarto (solo Q1-Q4) per squadra."""
    last = p.sort_values("t").groupby(["game_id", "period"]).tail(1)[["game_id", "period", "home_score", "away_score"]]
    last = last.sort_values(["game_id", "period"])
    last["h_pq"] = last.groupby("game_id")["home_score"].diff().fillna(last["home_score"])
    last["a_pq"] = last.groupby("game_id")["away_score"].diff().fillna(last["away_score"])
    last = last[last["period"] <= 4].merge(games[["game_id", "home_team", "away_team"]], on="game_id")
    h = last.rename(columns={"home_team": "team"}).assign(m=lambda d: d["h_pq"] - d["a_pq"])[["team", "period", "m"]]
    a = last.rename(columns={"away_team": "team"}).assign(m=lambda d: d["a_pq"] - d["h_pq"])[["team", "period", "m"]]
    return pd.concat([h, a]).groupby(["team", "period"])["m"].mean().unstack("period").add_prefix("Q").reset_index()


# ------------------------------------------------------------------ quintetti / on-off
def _row_stats(p: pd.DataFrame) -> pd.DataFrame:
    r = p[["game_id", "side", "event", "points", "result", "reb_type", "shot_type", "dt", "hkey", "akey", "home_team", "away_team"]].copy()
    fga = (r["event"] == "shot").astype(int)
    fta = (r["event"] == "ft").astype(int)
    orb = ((r["event"] == "rebound") & (r["reb_type"] == "off")).astype(int)
    tov = (r["event"] == "turnover").astype(int)
    r["poss"] = fga + C.FT_FACTOR * fta - orb + tov
    r["fga"], r["fta"] = fga, fta
    r["fgm"] = ((r["event"] == "shot") & (r["result"] == "made")).astype(int)
    r["fg3m"] = r["fgm"] * (r["shot_type"] == "3pt")
    r["ast"] = (p["assist"] != "").astype(int)
    r["tov"] = tov
    r["oreb"], r["dreb"] = orb, ((r["event"] == "rebound") & (r["reb_type"] == "def")).astype(int)
    return r


STAT_CF = ["poss", "points", "fga", "fgm", "fg3m", "fta", "tov", "oreb", "dreb", "ast"]


def lineup_stats(p: pd.DataFrame) -> pd.DataFrame:
    """Statistiche per quintetto (squadra, 5 giocatori)."""
    r = _row_stats(p)
    parts = []
    for side, key, okey, team_col in (("H", "hkey", "akey", "home_team"), ("A", "akey", "hkey", "away_team")):
        own = r[r["side"] == side].groupby([team_col, key])[STAT_CF].sum()
        opp = r[r["side"] == ("A" if side == "H" else "H")].groupby([team_col, key])[STAT_CF].sum().add_prefix("opp_")
        sec = r.groupby([team_col, key])["dt"].sum().rename("sec")
        d = pd.concat([sec, own, opp], axis=1).fillna(0)
        d.index.names = ["team", "lineup"]
        parts.append(d.reset_index())
    out = pd.concat(parts).groupby(["team", "lineup"], as_index=False).sum()
    out["min"] = out["sec"] / 60
    out["pts"], out["opp_pts"] = out["points"], out["opp_points"]
    out["ortg"] = 100 * out["pts"] / out["poss"].replace(0, np.nan)
    out["drtg"] = 100 * out["opp_pts"] / out["opp_poss"].replace(0, np.nan)
    out["net"] = out["ortg"] - out["drtg"]
    out["efg"] = 100 * (out["fgm"] + 0.5 * out["fg3m"]) / out["fga"].replace(0, np.nan)
    out["opp_efg"] = 100 * (out["opp_fgm"] + 0.5 * out["opp_fg3m"]) / out["opp_fga"].replace(0, np.nan)
    out["pm"] = out["pts"] - out["opp_pts"]
    out["players"] = out["lineup"].str.split("|")
    return out[out["lineup"].str.count(r"\|") == 4].sort_values("sec", ascending=False).reset_index(drop=True)


def pair_stats(lu: pd.DataFrame, min_minutes=30.0) -> pd.DataFrame:
    """Coppie di compagni: somma delle statistiche dei quintetti in cui giocano insieme."""
    rows = []
    for _, r in lu.iterrows():
        for a, b in itertools.combinations(sorted(r["players"]), 2):
            rows.append((r["team"], a, b, r["sec"], r["pts"], r["opp_pts"], r["poss"], r["opp_poss"]))
    if not rows:
        return pd.DataFrame()
    d = pd.DataFrame(rows, columns=["team", "p1", "p2", "sec", "pts", "opp_pts", "poss", "opp_poss"])
    d = d.groupby(["team", "p1", "p2"], as_index=False).sum()
    d["min"] = d["sec"] / 60
    d["ortg"] = 100 * d["pts"] / d["poss"]
    d["drtg"] = 100 * d["opp_pts"] / d["opp_poss"]
    d["net"] = d["ortg"] - d["drtg"]
    return d[d["min"] >= min_minutes].sort_values("net", ascending=False).reset_index(drop=True)


def on_off(p: pd.DataFrame) -> pd.DataFrame:
    """Net rating con il giocatore in campo / in panchina."""
    r = _row_stats(p)
    frames = []
    for side, cols, team_col in (("H", LINEUP_HOME, "home_team"), ("A", LINEUP_AWAY, "away_team")):
        base = r.assign(team=p[team_col], own=(r["side"] == side))
        base["f_pts"] = np.where(base["own"], base["points"], 0)
        base["f_poss"] = np.where(base["own"], base["poss"], 0)
        base["a_pts"] = np.where(~base["own"] & (base["side"] != ""), base["points"], 0)
        base["a_poss"] = np.where(~base["own"] & (base["side"] != ""), base["poss"], 0)
        keep = base[["game_id", "team", "dt", "f_pts", "f_poss", "a_pts", "a_poss"]]
        for c in cols:
            frames.append(keep.assign(player=p[c]))
    long = pd.concat(frames)
    long = long[long["player"] != ""]
    on = long.groupby(["player", "team"])[["dt", "f_pts", "f_poss", "a_pts", "a_poss"]].sum()
    tot_rows = []
    for side, team_col in (("H", "home_team"), ("A", "away_team")):
        b = r.assign(team=p[team_col], own=(r["side"] == side))
        b["f_pts"] = np.where(b["own"], b["points"], 0)
        b["f_poss"] = np.where(b["own"], b["poss"], 0)
        b["a_pts"] = np.where(~b["own"] & (b["side"] != ""), b["points"], 0)
        b["a_poss"] = np.where(~b["own"] & (b["side"] != ""), b["poss"], 0)
        tot_rows.append(b.groupby("team")[["dt", "f_pts", "f_poss", "a_pts", "a_poss"]].sum())
    tot = pd.concat(tot_rows).groupby(level=0).sum()
    on = on.reset_index()
    off = tot.reindex(on["team"]).reset_index(drop=True)
    on["on_min"] = on["dt"] / 60
    on["on_net"] = 100 * on["f_pts"] / on["f_poss"] - 100 * on["a_pts"] / on["a_poss"]
    off_net = 100 * (off["f_pts"] - on["f_pts"]) / (off["f_poss"] - on["f_poss"]) - 100 * (off["a_pts"] - on["a_pts"]) / (off["a_poss"] - on["a_poss"])
    off_min = (off["dt"] - on["dt"]) / 60
    on["off_net"] = np.where(off_min >= 20, off_net, np.nan)
    on["on_off"] = on["on_net"] - on["off_net"]
    return on[["player", "team", "on_min", "on_net", "off_net", "on_off"]]


def clutch_player_stats(shots: pd.DataFrame) -> pd.DataFrame:
    c = shots[shots["clutch"] == 1]
    if c.empty:
        return pd.DataFrame(columns=["player", "team", "clutch_fga", "clutch_fgm", "clutch_pts"])
    return c.groupby(["player", "team"]).agg(clutch_fga=("made", "size"), clutch_fgm=("made", "sum"),
                                              clutch_pts=("pts_fg", "sum") if "pts_fg" in c else ("points", "sum")).reset_index()
