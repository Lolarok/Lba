"""Coordinate di tiro, zone del campo FIBA e valore atteso (xPts)."""
import numpy as np
import pandas as pd

from . import config as C

ZONES = ["rim", "paint", "mid_short", "mid_long", "c3_l", "c3_r", "ab3_l", "ab3_c", "ab3_r"]
ZONE_LABEL = {
    "rim": "Al ferro", "paint": "Area (fuori dal ferro)", "mid_short": "Media corta",
    "mid_long": "Media lunga", "c3_l": "Tripla angolo sx", "c3_r": "Tripla angolo dx",
    "ab3_l": "Tripla sx", "ab3_c": "Tripla centrale", "ab3_r": "Tripla dx",
}
ZONE_GROUP = {
    "rim": "Ferro", "paint": "Area", "mid_short": "Media", "mid_long": "Media",
    "c3_l": "Angolo", "c3_r": "Angolo", "ab3_l": "Tripla", "ab3_c": "Tripla", "ab3_r": "Tripla",
}
THREE_ZONES = {"c3_l", "c3_r", "ab3_l", "ab3_c", "ab3_r"}

DEFAULT_XY = dict(x_min=-7.5, x_max=7.5, y_min=0.0, y_max=14.0,
                  swap=False, flip_x=False, flip_y=False, fold=False)


def normalize_xy(x, y, cfg=None):
    """Porta le coordinate grezze nel sistema canonico: metri, x in [-7.5, 7.5], y in [0, 14]
    con la linea di fondo a y=0 e il canestro a (0, 1.575)."""
    c = {**DEFAULT_XY, **(cfg or {})}
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if c["swap"]:
        x, y = y, x
    u = (x - c["x_min"]) / (c["x_max"] - c["x_min"])
    v = (y - c["y_min"]) / (c["y_max"] - c["y_min"])
    if c["flip_x"]:
        u = 1 - u
    if c["flip_y"]:
        v = 1 - v
    if c["fold"]:
        # campo intero: ripiega la meta' campo lontana sulla vicina (specchiando anche x)
        far = v > 0.5
        u = np.where(far, 1 - u, u)
        v = np.where(far, 1 - v, v) * 2
    return (u - 0.5) * C.COURT_W, v * C.COURT_HALF


def classify_zone(x, y, shot_type=None):
    """Zona del campo per ogni tiro (vettoriale)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    dy = y - C.BASKET_Y
    d = np.hypot(x, dy)
    theta = np.degrees(np.arctan2(dy, x))            # 0..180
    corner_y = C.BASKET_Y + np.sqrt(C.THREE_R ** 2 - C.CORNER_X ** 2)
    if shot_type is None:
        is3 = d >= C.THREE_R - 0.05
    else:
        is3 = np.asarray(shot_type) == "3pt"
    in_lane = (np.abs(x) <= C.LANE_HALF) & (y <= C.LANE_LEN)
    out = np.full(x.shape, "mid_long", dtype=object)
    out = np.where(d <= 4.5, "mid_short", out)
    out = np.where(in_lane, "paint", out)
    out = np.where(d <= 1.5, "rim", out)
    corner = is3 & (np.abs(x) >= C.CORNER_X - 0.05) & (y <= corner_y + 0.15)
    ab3 = np.where(theta >= 120, "ab3_l", np.where(theta <= 60, "ab3_r", "ab3_c"))
    out = np.where(is3, ab3, out)
    out = np.where(corner, np.where(x < 0, "c3_l", "c3_r"), out)
    return out


def league_zone_table(shots: pd.DataFrame) -> pd.DataFrame:
    """FG% e punti attesi per tiro (xPPS) per zona, calcolati sull'intera lega."""
    if shots.empty:
        return pd.DataFrame(columns=["zone", "fga", "fgm", "fg_pct", "xpps"]).set_index("zone")
    t = shots.groupby("zone").agg(fga=("made", "size"), fgm=("made", "sum"))
    t["fg_pct"] = t["fgm"] / t["fga"]
    t["xpps"] = t["fg_pct"] * np.where(t.index.isin(THREE_ZONES), 3, 2)
    return t.reindex(ZONES)


def add_expected(shots: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    s = shots.copy()
    s["xpts"] = s["zone"].map(table["xpps"]).astype(float)
    s["pts_fg"] = s["made"] * np.where(s["shot_type"] == "3pt", 3, 2)
    return s


def summarize_shots(s: pd.DataFrame) -> dict:
    """Riassunto di un insieme di tiri (giocatore, squadra, avversari...)."""
    n = len(s)
    if n == 0:
        return {}
    out = dict(
        shots=n,
        pps=s["pts_fg"].mean(),
        xpps=s["xpts"].mean(),
        rim_share=100 * (s["zone"] == "rim").mean(),
        mid_share=100 * s["zone"].isin(["mid_short", "mid_long"]).mean(),
        three_share=100 * (s["shot_type"] == "3pt").mean(),
        corner3_share=100 * s["zone"].isin(["c3_l", "c3_r"]).mean(),
        ast_share=100 * s.loc[s["made"] == 1, "assisted"].mean() if (s["made"] == 1).any() else np.nan,
    )
    out["shot_making"] = out["pps"] - out["xpps"]
    rim = s[s["zone"] == "rim"]
    out["rim_fg_pct"] = 100 * rim["made"].mean() if len(rim) else np.nan
    return out
