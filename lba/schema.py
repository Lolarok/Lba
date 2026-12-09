"""Contratto dati dell'app.

Tre file CSV in `data/` (o `data/demo/`):

games.csv      una riga per partita
boxscores.csv  una riga per giocatore per partita
pbp.csv        una riga per evento (play-by-play)

`pbp.csv` e' opzionale: senza di esso l'app funziona ma mappe di tiro, quintetti,
clutch e metriche "da possesso" sono disattivate.
"""
import pandas as pd

GAMES_COLS = ["game_id", "round", "date", "home_team", "away_team", "home_score", "away_score"]

BOX_COLS = [
    "game_id", "team", "player", "starter", "min",
    "pts", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta",
    "oreb", "dreb", "ast", "tov", "stl", "blk", "pf",
]
BOX_OPTIONAL = {"fd": 0, "blka": 0, "pm": 0}   # falli subiti, stoppate subite, +/-

PBP_COLS = [
    "game_id", "period", "clock", "team", "player", "event", "result", "points",
    "shot_type", "x", "y", "assist", "block", "steal", "reb_type",
    "entered", "left", "home_score", "away_score",
]
LINEUP_HOME = [f"h{i}" for i in range(1, 6)]
LINEUP_AWAY = [f"a{i}" for i in range(1, 6)]

# event: shot | ft | rebound | turnover | foul | sub | timeout | other
EVENTS = ["shot", "ft", "rebound", "turnover", "foul", "sub", "timeout", "other"]

REQUIRED = {"games": GAMES_COLS, "box": BOX_COLS}


def check_columns(df: pd.DataFrame, required, name: str):
    """Ritorna (ok, colonne_mancanti)."""
    missing = [c for c in required if c not in df.columns]
    return (len(missing) == 0, missing)


def coerce_box(box: pd.DataFrame) -> pd.DataFrame:
    box = box.copy()
    for c, d in BOX_OPTIONAL.items():
        if c not in box.columns:
            box[c] = d
    num = [c for c in BOX_COLS if c not in ("game_id", "team", "player")] + list(BOX_OPTIONAL)
    for c in num:
        box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0)
    box["game_id"] = box["game_id"].astype(str)
    return box


def coerce_games(games: pd.DataFrame) -> pd.DataFrame:
    g = games.copy()
    g["game_id"] = g["game_id"].astype(str)
    g["round"] = pd.to_numeric(g["round"], errors="coerce").astype("Int64")
    g["date"] = pd.to_datetime(g["date"], errors="coerce")
    for c in ("home_score", "away_score"):
        g[c] = pd.to_numeric(g[c], errors="coerce")
    return g


def coerce_pbp(pbp: pd.DataFrame) -> pd.DataFrame:
    p = pbp.copy()
    p["game_id"] = p["game_id"].astype(str)
    for c in ("period", "clock", "points", "x", "y", "home_score", "away_score"):
        if c in p.columns:
            p[c] = pd.to_numeric(p[c], errors="coerce")
    for c in ("team", "player", "event", "result", "shot_type", "assist", "block",
              "steal", "reb_type", "entered", "left"):
        if c not in p.columns:
            p[c] = ""
        p[c] = p[c].fillna("").astype(str)
    p["points"] = p["points"].fillna(0)
    return p


TEAM_ROW = "(Squadra)"   # riga del box con rimbalzi/palle perse di squadra (non e' un giocatore)
