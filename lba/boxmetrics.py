"""Metriche calcolate dai box score (squadre e giocatori)."""
import numpy as np
import pandas as pd

from . import config as C

SUM_COLS = ["min", "pts", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb",
            "ast", "tov", "stl", "blk", "pf", "fd", "blka"]


def _div(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(b == 0, np.nan, a / b)
    return out


def add_basic(df: pd.DataFrame, prefix: str = "") -> pd.DataFrame:
    p = prefix
    df[p + "fgm"] = df[p + "fg2m"] + df[p + "fg3m"]
    df[p + "fga"] = df[p + "fg2a"] + df[p + "fg3a"]
    df[p + "reb"] = df[p + "oreb"] + df[p + "dreb"]
    df[p + "poss_own"] = df[p + "fga"] + C.FT_FACTOR * df[p + "fta"] - df[p + "oreb"] + df[p + "tov"]
    return df


# ------------------------------------------------------------------ SQUADRE
def team_games(box: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Una riga per squadra per partita, con le cifre dell'avversario (prefisso o_)."""
    tg = box.groupby(["game_id", "team"], as_index=False)[SUM_COLS].sum()
    g = games.dropna(subset=["home_score", "away_score"])
    home = g.rename(columns={"home_team": "team", "away_team": "opp", "home_score": "score", "away_score": "opp_score"})
    home["home"] = 1
    away = g.rename(columns={"away_team": "team", "home_team": "opp", "away_score": "score", "home_score": "opp_score"})
    away["home"] = 0
    cols = ["game_id", "round", "date", "team", "opp", "score", "opp_score", "home"]
    sched = pd.concat([home[cols], away[cols]], ignore_index=True)
    tg = sched.merge(tg, on=["game_id", "team"], how="inner")
    opp = tg[["game_id", "team"] + SUM_COLS].rename(columns={"team": "opp", **{c: "o_" + c for c in SUM_COLS}})
    tg = tg.merge(opp, on=["game_id", "opp"], how="left")
    add_basic(tg)
    add_basic(tg, "o_")
    tg["poss"] = 0.5 * (tg["poss_own"] + tg["o_poss_own"])
    tg["win"] = (tg["score"] > tg["opp_score"]).astype(int)
    return tg.sort_values(["team", "round", "game_id"]).reset_index(drop=True)


def team_advanced(tg: pd.DataFrame) -> pd.DataFrame:
    sums = [c for c in tg.columns if c in SUM_COLS or c.startswith("o_") or c in
            ("fgm", "fga", "reb", "poss", "poss_own", "score", "opp_score", "win")]
    t = tg.groupby("team")[list(dict.fromkeys(sums))].sum()
    t["gp"] = tg.groupby("team").size()
    t["w"] = t["win"]
    t["l"] = t["gp"] - t["win"]
    t["win_pct"] = t["w"] / t["gp"]
    tm5 = t["min"] / 5
    t["pts_pg"] = t["score"] / t["gp"]
    t["opp_pts_pg"] = t["opp_score"] / t["gp"]
    t["margin"] = t["pts_pg"] - t["opp_pts_pg"]
    t["poss_pg"] = t["poss"] / t["gp"]
    t["pace"] = C.GAME_MIN * t["poss"] / tm5
    t["ortg"] = 100 * t["score"] / t["poss"]
    t["drtg"] = 100 * t["opp_score"] / t["poss"]
    t["net"] = t["ortg"] - t["drtg"]
    t["efg"] = 100 * (t["fgm"] + 0.5 * t["fg3m"]) / t["fga"]
    t["ts"] = 100 * t["pts"] / (2 * (t["fga"] + C.FT_FACTOR * t["fta"]))
    t["tov_pct"] = 100 * t["tov"] / (t["fga"] + C.FT_FACTOR * t["fta"] + t["tov"])
    t["orb_pct"] = 100 * t["oreb"] / (t["oreb"] + t["o_dreb"])
    t["drb_pct"] = 100 * t["dreb"] / (t["dreb"] + t["o_oreb"])
    t["ftr"] = 100 * t["fta"] / t["fga"]
    t["three_par"] = 100 * t["fg3a"] / t["fga"]
    t["fg2_pct"] = 100 * t["fg2m"] / t["fg2a"]
    t["fg3_pct"] = 100 * t["fg3m"] / t["fg3a"]
    t["ft_pct"] = 100 * t["ftm"] / t["fta"]
    t["ast_pct"] = 100 * t["ast"] / t["fgm"]
    t["ast_to"] = t["ast"] / t["tov"]
    t["stl_pct"] = 100 * t["stl"] / t["poss"]
    t["blk_pct"] = 100 * t["blk"] / t["o_fg2a"]
    t["pf_pg"] = t["pf"] / t["gp"]
    t["opp_efg"] = 100 * (t["o_fgm"] + 0.5 * t["o_fg3m"]) / t["o_fga"]
    t["opp_tov_pct"] = 100 * t["o_tov"] / (t["o_fga"] + C.FT_FACTOR * t["o_fta"] + t["o_tov"])
    t["opp_orb_pct"] = 100 * t["o_oreb"] / (t["o_oreb"] + t["dreb"])
    t["opp_ftr"] = 100 * t["o_fta"] / t["o_fga"]
    t["opp_three_par"] = 100 * t["o_fg3a"] / t["o_fga"]
    t["opp_fg3_pct"] = 100 * t["o_fg3m"] / t["o_fg3a"]
    t["opp_fg2_pct"] = 100 * t["o_fg2m"] / t["o_fg2a"]
    return t.reset_index()


# ---------------------------------------------------------------- GIOCATORI
def player_game_scores(box: pd.DataFrame) -> pd.DataFrame:
    b = box.copy()
    add_basic(b)
    b["fgm"] = b["fg2m"] + b["fg3m"]
    b["gmsc"] = (b["pts"] + 0.4 * b["fgm"] - 0.7 * b["fga"] - 0.4 * (b["fta"] - b["ftm"]) + 0.7 * b["oreb"]
                 + 0.3 * b["dreb"] + b["stl"] + 0.7 * b["ast"] + 0.7 * b["blk"] - 0.4 * b["pf"] - b["tov"])
    b["pir"] = (b["pts"] + b["reb"] + b["ast"] + b["stl"] + b["blk"] + b["fd"]
                - (b["fga"] - b["fgm"]) - (b["fta"] - b["ftm"]) - b["tov"] - b["blka"] - b["pf"])
    b["pie_num"] = (b["pts"] + b["fgm"] + b["ftm"] - b["fga"] - b["fta"] + b["dreb"] + 0.5 * b["oreb"]
                    + b["ast"] + b["stl"] + 0.5 * b["blk"] - b["pf"] - b["tov"])
    gt = b.groupby("game_id")["pie_num"].transform("sum")
    b["pie_game_total"] = gt
    return b


def player_advanced(box: pd.DataFrame, tg: pd.DataFrame, team_adv: pd.DataFrame) -> pd.DataFrame:
    """Statistiche avanzate per (giocatore, squadra)."""
    b = player_game_scores(box)
    b = b[b["min"] > 0]
    keys = ["player", "team"]
    sums = SUM_COLS + ["fgm", "fga", "reb", "gmsc", "pir", "pie_num", "pie_game_total"]
    p = b.groupby(keys)[sums].sum()
    p["gp"] = b.groupby(keys).size()
    p["gs"] = b.groupby(keys)["starter"].sum()
    p["gmsc_sd"] = b.groupby(keys)["gmsc"].std()
    p["good_games_pct"] = 100 * b[b["min"] >= 10].assign(g=lambda d: d["gmsc"] >= 10).groupby(keys)["g"].mean()
    p = p.reset_index()
    p["gmsc_pg"] = p["gmsc"] / p["gp"]
    p["pir_pg"] = p["pir"] / p["gp"]
    p["pie"] = 100 * p["pie_num"] / p["pie_game_total"]
    p["mpg"] = p["min"] / p["gp"]
    for c in ("pts", "reb", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta"):
        p[c + "_pg"] = p[c] / p["gp"]
        p[c + "_40"] = C.GAME_MIN * p[c] / p["min"]

    t = team_adv.set_index("team")
    tt = p["team"].map
    T = lambda c: p["team"].map(t[c])   # noqa: E731
    tm5 = T("min") / 5
    teamfga, teamfta, teamtov, teamfgm = T("fga"), T("fta"), T("tov"), T("fgm")

    p["fg2_pct"] = 100 * _div(p["fg2m"], p["fg2a"])
    p["fg3_pct"] = 100 * _div(p["fg3m"], p["fg3a"])
    p["ft_pct"] = 100 * _div(p["ftm"], p["fta"])
    p["efg"] = 100 * _div(p["fgm"] + 0.5 * p["fg3m"], p["fga"])
    p["ts"] = 100 * _div(p["pts"], 2 * (p["fga"] + C.FT_FACTOR * p["fta"]))
    p["three_par"] = 100 * _div(p["fg3a"], p["fga"])
    p["ftr"] = 100 * _div(p["fta"], p["fga"])
    p["usg"] = 100 * _div((p["fga"] + C.FT_FACTOR * p["fta"] + p["tov"]) * tm5,
                          p["min"] * (teamfga + C.FT_FACTOR * teamfta + teamtov))
    p["ast_pct"] = 100 * _div(p["ast"], (p["min"] / tm5) * teamfgm - p["fgm"])
    p["tov_pct"] = 100 * _div(p["tov"], p["fga"] + C.FT_FACTOR * p["fta"] + p["tov"])
    p["orb_pct"] = 100 * _div(p["oreb"] * tm5, p["min"] * (T("oreb") + T("o_dreb")))
    p["drb_pct"] = 100 * _div(p["dreb"] * tm5, p["min"] * (T("dreb") + T("o_oreb")))
    p["trb_pct"] = 100 * _div(p["reb"] * tm5, p["min"] * (T("reb") + T("o_reb")))
    p["stl_pct"] = 100 * _div(p["stl"] * tm5, p["min"] * T("poss"))
    p["blk_pct"] = 100 * _div(p["blk"] * tm5, p["min"] * T("o_fg2a"))
    p["ast_to"] = _div(p["ast"], p["tov"])
    p["stocks_40"] = p["stl_40"] + p["blk_40"]
    p["rim_ft_40"] = np.nan  # riempita dal modulo PBP (tiri al ferro + liberi)

    p["ortg"], p["drtg"], p["stop_pct"] = _oliver(p, T, tm5)
    p["net_ind"] = p["ortg"] - p["drtg"]
    return p


def _oliver(p, T, tm5):
    """Offensive/Defensive Rating individuali (Dean Oliver, 'Basketball on Paper')."""
    mp = p["min"]
    t_min = T("min")
    t_fgm, t_fga, t_ftm, t_fta = T("fgm"), T("fga"), T("ftm"), T("fta")
    t_pts, t_ast, t_oreb, t_tov, t_fg3m = T("pts"), T("ast"), T("oreb"), T("tov"), T("fg3m")
    o_dreb = T("o_dreb")
    fgm, fga, ftm, fta, ast, oreb, tov, pts, fg3m = (p[c] for c in ("fgm", "fga", "ftm", "fta", "ast", "oreb", "tov", "pts", "fg3m"))

    qast = ((mp / tm5) * (1.14 * ((t_ast - ast) / t_fgm))
            + ((((t_ast / t_min) * mp * 5 - ast) / ((t_fgm / t_min) * mp * 5 - fgm)) * (1 - (mp / tm5))))
    fg_part = fgm * (1 - 0.5 * ((pts - ftm) / (2 * fga)) * qast)
    ast_part = 0.5 * (((t_pts - t_ftm) - (pts - ftm)) / (2 * (t_fga - fga))) * ast
    ft_pct = ftm / fta
    ft_part = (1 - (1 - ft_pct) ** 2) * C.FT_FACTOR * fta
    t_ft_pct = t_ftm / t_fta
    t_sc_poss = t_fgm + (1 - (1 - t_ft_pct) ** 2) * t_fta * C.FT_FACTOR
    t_orb_pct = t_oreb / (t_oreb + o_dreb)
    t_play_pct = t_sc_poss / (t_fga + t_fta * C.FT_FACTOR + t_tov)
    t_orb_w = ((1 - t_orb_pct) * t_play_pct) / ((1 - t_orb_pct) * t_play_pct + t_orb_pct * (1 - t_play_pct))
    orb_part = oreb * t_orb_w * t_play_pct
    sc_poss = (fg_part + ast_part + ft_part) * (1 - (t_oreb / t_sc_poss) * t_orb_w * t_play_pct) + orb_part
    fg_x = (fga - fgm) * (1 - 1.07 * t_orb_pct)
    ft_x = ((1 - ft_pct) ** 2) * C.FT_FACTOR * fta
    tot_poss = sc_poss + fg_x + ft_x + tov
    pp_fg = 2 * (fgm + 0.5 * fg3m) * (1 - 0.5 * ((pts - ftm) / (2 * fga)) * qast)
    pp_ast = (2 * ((t_fgm - fgm + 0.5 * (t_fg3m - fg3m)) / (t_fgm - fgm)) * 0.5
              * (((t_pts - t_ftm) - (pts - ftm)) / (2 * (t_fga - fga))) * ast)
    pp_orb = oreb * t_orb_w * t_play_pct * (t_pts / (t_fgm + (1 - (1 - t_ft_pct) ** 2) * C.FT_FACTOR * t_fta))
    pprod = (pp_fg + pp_ast + ftm) * (1 - (t_oreb / t_sc_poss) * t_orb_w * t_play_pct) + pp_orb
    ortg = 100 * pprod / tot_poss

    # difesa (stops)
    o_fga, o_fgm, o_tov, o_fta, o_ftm, o_pts, o_oreb = (T("o_" + c) for c in ("fga", "fgm", "tov", "fta", "ftm", "pts", "oreb"))
    t_dreb, t_blk, t_stl, t_pf, t_poss = T("dreb"), T("blk"), T("stl"), T("pf"), T("poss")
    dor = o_oreb / (o_oreb + t_dreb)
    dfg = o_fgm / o_fga
    fmwt = (dfg * (1 - dor)) / (dfg * (1 - dor) + (1 - dfg) * dor)
    stops1 = p["stl"] + p["blk"] * fmwt * (1 - 1.07 * dor) + p["dreb"] * (1 - fmwt)
    stops2 = ((((o_fga - o_fgm - t_blk) / t_min) * fmwt * (1 - 1.07 * dor) + ((o_tov - t_stl) / t_min)) * mp
              + (p["pf"] / t_pf) * C.FT_FACTOR * o_fta * (1 - o_ftm / o_fta) ** 2)
    stop_pct = (stops1 + stops2) * t_min / (t_poss * mp)
    team_drtg = 100 * T("opp_score") / t_poss
    d_pts_sc = o_pts / (o_fgm + (1 - (1 - o_ftm / o_fta) ** 2) * o_fta * C.FT_FACTOR)
    drtg = team_drtg + 0.2 * (100 * d_pts_sc * (1 - stop_pct) - team_drtg)
    ortg = ortg.replace([np.inf, -np.inf], np.nan)
    return ortg, drtg, 100 * stop_pct
