"""Caricamento dei CSV e costruzione di tutte le tabelle usate dall'app."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import boxmetrics as bm
from . import config as C
from . import pbpmetrics as pm
from . import schema as S
from . import shots as SH


def pick_data_dir(base: Path = C.DATA_DIR):
    """Usa i dati reali se presenti, altrimenti i dati demo."""
    ok = (base / "games.csv").exists() and (base / "boxscores.csv").exists() and (base / "games.csv").stat().st_size > 50
    return (base, False) if ok else (C.DEMO_DIR, True)


def data_signature(d: Path) -> str:
    """Cambia ogni volta che i file cambiano (serve alla cache)."""
    parts = []
    for f in ("games.csv", "boxscores.csv", "pbp.csv", "config.json"):
        fp = Path(d) / f
        parts.append(f"{f}:{fp.stat().st_mtime_ns if fp.exists() else 0}")
    return "|".join(parts)


def read_config(d: Path) -> dict:
    fp = Path(d) / "config.json"
    if fp.exists():
        try:
            return json.loads(fp.read_text())
        except Exception:
            return {}
    return {}


def load_raw(d: Path):
    d = Path(d)
    games = S.coerce_games(pd.read_csv(d / "games.csv", dtype={"game_id": str}))
    box = S.coerce_box(pd.read_csv(d / "boxscores.csv", dtype={"game_id": str}))
    pbp = None
    if (d / "pbp.csv").exists() and (d / "pbp.csv").stat().st_size > 50:
        pbp = S.coerce_pbp(pd.read_csv(d / "pbp.csv", dtype={"game_id": str}))
    return games, box, pbp


def build(d: Path, xy_cfg: dict | None = None) -> dict:
    d = Path(d)
    cfg = read_config(d)
    xy = {**(cfg.get("xy") or {}), **(xy_cfg or {})}
    games, box, pbp = load_raw(d)
    games = games.dropna(subset=["home_score", "away_score"])
    box = box[box["game_id"].isin(games["game_id"])]

    tg = bm.team_games(box, games)
    team = bm.team_advanced(tg)
    player = bm.player_advanced(box, tg, team)
    box = box[box["player"] != S.TEAM_ROW]
    out = dict(games=games, box=box, tg=tg, has_pbp=pbp is not None, config=cfg, xy=xy)

    shots = ps = lineups = pairs = zone_table = None
    if pbp is not None:
        pbp = pbp[pbp["game_id"].isin(games["game_id"])]
        p = pm.prepare_pbp(pbp, games, box, xy)
        shots = pm.shots_table(p)
        zone_table = SH.league_zone_table(shots[shots["zone"].notna()])
        shots = SH.add_expected(shots[shots["zone"].notna()].copy(), zone_table)
        ps = pm.possessions(p)
        gp = tg.groupby("team").size()
        team = team.merge(pm.team_shot_metrics(shots, zone_table), on="team", how="left")
        team = team.merge(pm.team_possession_metrics(ps, gp), on="team", how="left", suffixes=("", "_ps"))
        team = team.merge(pm.runs_table(p), on="team", how="left")
        team = team.merge(pm.clutch_games(p, games), on="team", how="left")
        quarters = pm.period_margins(p, games)
        team = team.merge(quarters, on="team", how="left")
        team["clutch_w"] = team["clutch_w"].fillna(0)
        team["clutch_l"] = team["clutch_l"].fillna(0)
        lineups = pm.lineup_stats(p)
        pairs = pm.pair_stats(lineups)
        player = player.drop(columns=["rim_ft_40"]).merge(pm.player_shot_metrics(shots, zone_table, player), on=["player", "team"], how="left")
        player = player.merge(pm.on_off(p), on=["player", "team"], how="left")
        player = player.merge(pm.clutch_player_stats(shots), on=["player", "team"], how="left")
    out.update(shots=shots, ps=ps, lineups=lineups, pairs=pairs, zone_table=zone_table)

    out["team"], out["player"] = team, player
    # andamento per turno
    tg2 = tg.copy()
    tg2["pts_diff"] = tg2["score"] - tg2["opp_score"]
    tg2["net_game"] = 100 * tg2["pts_diff"] / tg2["poss"]
    tg2 = tg2.sort_values(["team", "round"])
    for c in ("score", "opp_score", "poss"):
        tg2["cum_" + c] = tg2.groupby("team")[c].cumsum()
    tg2["cum_net"] = 100 * (tg2["cum_score"] - tg2["cum_opp_score"]) / tg2["cum_poss"]
    out["trend"] = tg2[["team", "round", "game_id", "opp", "score", "opp_score", "home", "net_game", "cum_net", "win"]]
    out["last_round"] = int(games["round"].max()) if len(games) else 0
    out["n_games"] = len(games)
    return out


def player_label(row) -> str:
    return f"{row['player']} · {row['team']}"
