"""Grafici matplotlib (campo FIBA, mappe di tiro, radar, barre percentili...)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Arc, Circle, Rectangle

from . import config as C
from . import shots as SH

INK = "#1f2937"
MUTED = "#6b7280"
GRID = "#e5e7eb"
ACCENT = "#e8590c"
GOOD = "#2f855a"
BAD = "#c53030"
BLUE = "#2b6cb0"
LINE = "#374151"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 110, "savefig.bbox": "tight", "axes.titlesize": 11, "axes.titleweight": "bold",
})


def draw_court(ax, color=LINE, lw=1.2):
    by = C.BASKET_Y
    ax.add_patch(Rectangle((-C.COURT_W / 2, 0), C.COURT_W, C.COURT_HALF, fill=False, ec=color, lw=lw))
    ax.add_patch(Rectangle((-C.LANE_HALF, 0), 2 * C.LANE_HALF, C.LANE_LEN, fill=False, ec=color, lw=lw))
    ax.add_patch(Arc((0, C.LANE_LEN), 2 * C.FT_R, 2 * C.FT_R, theta1=0, theta2=180, ec=color, lw=lw))
    ax.add_patch(Arc((0, C.LANE_LEN), 2 * C.FT_R, 2 * C.FT_R, theta1=180, theta2=360, ec=color, lw=lw, ls=(0, (3, 3))))
    ax.add_patch(Arc((0, by), 2 * C.RA_R, 2 * C.RA_R, theta1=0, theta2=180, ec=color, lw=lw))
    ax.add_patch(Circle((0, by), 0.225, fill=False, ec=ACCENT, lw=lw + 0.3))
    ax.plot([-0.9, 0.9], [1.2, 1.2], color=color, lw=lw + 0.6)
    corner_y = by + np.sqrt(C.THREE_R ** 2 - C.CORNER_X ** 2)
    ax.plot([-C.CORNER_X, -C.CORNER_X], [0, corner_y], color=color, lw=lw)
    ax.plot([C.CORNER_X, C.CORNER_X], [0, corner_y], color=color, lw=lw)
    th1 = np.degrees(np.arctan2(corner_y - by, C.CORNER_X))
    ax.add_patch(Arc((0, by), 2 * C.THREE_R, 2 * C.THREE_R, theta1=th1, theta2=180 - th1, ec=color, lw=lw))
    ax.add_patch(Arc((0, C.COURT_HALF), 3.6, 3.6, theta1=180, theta2=360, ec=color, lw=lw))
    ax.set_xlim(-C.COURT_W / 2 - 0.3, C.COURT_W / 2 + 0.3)
    ax.set_ylim(-0.3, C.COURT_HALF + 0.3)
    ax.set_aspect("equal")
    ax.axis("off")
    return ax


def _fig_court(h=5.2):
    fig, ax = plt.subplots(figsize=(h * 15.6 / 14.6, h))
    draw_court(ax)
    return fig, ax


def shot_scatter(shots: pd.DataFrame, title: str = ""):
    fig, ax = _fig_court()
    miss, made = shots[shots["made"] == 0], shots[shots["made"] == 1]
    ax.scatter(miss["x"], miss["y"], marker="x", s=18, c="#9ca3af", lw=0.9, label=f"Sbagliati ({len(miss)})", zorder=3)
    ax.scatter(made["x"], made["y"], marker="o", s=26, facecolors="none", edgecolors=GOOD, lw=1.3,
               label=f"Segnati ({len(made)})", zorder=4)
    ax.legend(loc="upper center", ncol=2, frameon=False, fontsize=8, bbox_to_anchor=(0.5, 1.0))
    if title:
        ax.set_title(title, loc="left")
    return fig


def shot_bubbles(sel: pd.DataFrame, league: pd.DataFrame, cell: float = 1.1, min_shots: int = 3, title: str = "", metric: str = "pps"):
    """Mappa 'alla Goldsberry': cerchio = frequenza, colore = punti per tiro rispetto alla media lega nella stessa cella."""
    fig, ax = _fig_court()
    if len(sel) == 0:
        return fig
    gx = np.floor((sel["x"] + C.COURT_W / 2) / cell).astype(int)
    gy = np.floor(sel["y"] / cell).astype(int)
    lx = np.floor((league["x"] + C.COURT_W / 2) / cell).astype(int)
    ly = np.floor(league["y"] / cell).astype(int)
    s = sel.assign(gx=gx, gy=gy).groupby(["gx", "gy"]).agg(n=("made", "size"), pps=("pts_fg", "mean"), fg=("made", "mean")).reset_index()
    lg = league.assign(gx=lx, gy=ly).groupby(["gx", "gy"]).agg(ln=("made", "size"), lpps=("pts_fg", "mean"), lfg=("made", "mean")).reset_index()
    s = s.merge(lg, on=["gx", "gy"], how="left")
    s = s[s["n"] >= min_shots]
    if s.empty:
        return fig
    # stima "ritirata" verso la media lega: con pochi tiri la differenza pesa meno (evita colori casuali)
    k = 12.0
    raw = (s["pps"] - s["lpps"]) if metric == "pps" else 100 * (s["fg"] - s["lfg"])
    s["diff"] = raw * s["n"] / (s["n"] + k)
    lim = 0.30 if metric == "pps" else 15
    cx = (s["gx"] + 0.5) * cell - C.COURT_W / 2
    cy = (s["gy"] + 0.5) * cell
    size = 20 + 520 * np.sqrt(s["n"] / s["n"].max())
    sc = ax.scatter(cx, cy, s=size, c=s["diff"].clip(-lim, lim), cmap="RdBu_r", vmin=-lim, vmax=lim,
                    edgecolors="white", lw=0.6, alpha=0.92, zorder=3)
    cb = fig.colorbar(sc, ax=ax, fraction=0.03, pad=0.01, shrink=0.55)
    cb.set_label("punti/tiro vs lega" if metric == "pps" else "FG% vs lega (pt)", fontsize=8)
    cb.ax.tick_params(labelsize=7)
    cb.outline.set_visible(False)
    ax.text(-C.COURT_W / 2, C.COURT_HALF + 0.1, "Grandezza = frequenza · Colore = rispetto alla lega", fontsize=7, color=MUTED, va="bottom")
    if title:
        ax.set_title(title, loc="left", pad=14)
    return fig


def zone_bars(sel: pd.DataFrame, table: pd.DataFrame):
    """FG% per zona confrontata con la lega, con barre per volume."""
    rows = []
    for z in SH.ZONES:
        d = sel[sel["zone"] == z]
        rows.append((SH.ZONE_LABEL[z], len(d), d["made"].mean() if len(d) else np.nan, table.loc[z, "fg_pct"]))
    df = pd.DataFrame(rows, columns=["Zona", "Tiri", "FG%", "Lega"]).iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    y = np.arange(len(df))
    ax.barh(y, 100 * df["Lega"], height=0.62, color=GRID, label="Lega")
    cols = [GOOD if (f >= l) else BAD for f, l in zip(df["FG%"].fillna(0), df["Lega"])]
    ax.barh(y, 100 * df["FG%"].fillna(0), height=0.3, color=cols, label="Selezione")
    ax.set_yticks(y, [f"{z}  ({n})" for z, n in zip(df["Zona"], df["Tiri"])], fontsize=8)
    ax.set_xlabel("FG%")
    ax.set_xlim(0, 80)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    return fig


def pct_bars(pcts: pd.Series, labels: dict, title: str = "", n: int = 14):
    """Barre dei percentili: i migliori e i peggiori indicatori."""
    s = pcts.dropna().sort_values()
    if len(s) > n:
        s = pd.concat([s.iloc[: n // 2], s.iloc[-n // 2:]])
    fig, ax = plt.subplots(figsize=(6.2, 0.32 * len(s) + 0.8))
    cols = [BAD if v <= 25 else (GOOD if v >= 75 else MUTED) for v in s.values]
    ax.barh(range(len(s)), s.values, color=cols, height=0.62)
    ax.set_yticks(range(len(s)), [labels.get(k, k) for k in s.index], fontsize=8)
    ax.axvline(50, color=GRID, lw=1, zorder=0)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Percentile (100 = migliore)")
    if title:
        ax.set_title(title, loc="left")
    return fig


def radar(labels, series: dict, title: str = ""):
    """Radar sui percentili (0-100). series: nome -> lista valori."""
    n = len(labels)
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    ang += ang[:1]
    fig = plt.figure(figsize=(5.4, 5.2))
    ax = fig.add_subplot(111, polar=True)
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_ylim(0, 100)
    ax.set_yticks([25, 50, 75])
    ax.set_yticklabels(["", "", ""])
    ax.set_xticks(ang[:-1], labels, fontsize=8)
    ax.grid(color=GRID)
    ax.spines["polar"].set_color(GRID)
    palette = [ACCENT, BLUE, GOOD, "#805ad5"]
    for i, (name, vals) in enumerate(series.items()):
        v = list(np.nan_to_num(vals, nan=0)) + [np.nan_to_num(vals, nan=0)[0]]
        ax.plot(ang, v, color=palette[i % 4], lw=2, label=name)
        ax.fill(ang, v, color=palette[i % 4], alpha=0.15)
    if len(series) > 1:
        ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1), frameon=False, fontsize=8)
    if title:
        ax.set_title(title, loc="left", pad=18)
    return fig


def scatter_labeled(df, x, y, label, xlab, ylab, invert_x=False, invert_y=False, highlight=None, title=""):
    fig, ax = plt.subplots(figsize=(6.4, 5))
    ax.scatter(df[x], df[y], s=46, color=BLUE, alpha=0.85, zorder=3)
    if highlight is not None and highlight in set(df[label]):
        h = df[df[label] == highlight]
        ax.scatter(h[x], h[y], s=110, color=ACCENT, zorder=4)
    for _, r in df.iterrows():
        ax.annotate(str(r[label]).replace(" Basket", ""), (r[x], r[y]), xytext=(4, 3), textcoords="offset points", fontsize=7, color=MUTED)
    ax.axvline(df[x].mean(), color=GRID, lw=1, zorder=0)
    ax.axhline(df[y].mean(), color=GRID, lw=1, zorder=0)
    ax.set_xlabel(xlab)
    ax.set_ylabel(ylab)
    if invert_x:
        ax.invert_xaxis()
    if invert_y:
        ax.invert_yaxis()
    if title:
        ax.set_title(title, loc="left")
    return fig


def lines(df, x, y, group, highlight=None, ylabel="", title=""):
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for g, d in df.groupby(group):
        hl = g == highlight
        ax.plot(d[x], d[y], color=ACCENT if hl else GRID, lw=2.4 if hl else 1.1, zorder=3 if hl else 1, marker="o" if hl else None, ms=3)
    ax.axhline(0, color=MUTED, lw=0.6)
    ax.set_xlabel("Turno")
    ax.set_ylabel(ylabel)
    if title:
        ax.set_title(title, loc="left")
    return fig


def trend_bars(values, labels, ylabel="", title="", zero_line=True):
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    cols = [GOOD if v >= 0 else BAD for v in values]
    ax.bar(range(len(values)), values, color=cols, width=0.7)
    ax.set_xticks(range(len(values)), labels, fontsize=8, rotation=0)
    if zero_line:
        ax.axhline(0, color=MUTED, lw=0.6)
    ax.set_ylabel(ylabel)
    if title:
        ax.set_title(title, loc="left")
    return fig


def contributions_bar(contrib: pd.DataFrame, labels: dict, names: pd.Series, title=""):
    """Barre impilate: quanto ciascuna metrica contribuisce all'indice dei primi giocatori."""
    fig, ax = plt.subplots(figsize=(6.4, 0.42 * len(contrib) + 1.2))
    left_pos = np.zeros(len(contrib))
    left_neg = np.zeros(len(contrib))
    palette = ["#2b6cb0", "#e8590c", "#2f855a", "#805ad5", "#d69e2e", "#319795", "#b83280", "#718096"]
    for i, c in enumerate(contrib.columns):
        v = contrib[c].to_numpy()
        pos, neg = np.where(v > 0, v, 0), np.where(v < 0, v, 0)
        ax.barh(range(len(v)), pos, left=left_pos, color=palette[i % 8], height=0.64, label=labels.get(c, c))
        ax.barh(range(len(v)), neg, left=left_neg, color=palette[i % 8], height=0.64, alpha=0.55)
        left_pos += pos
        left_neg += neg
    ax.set_yticks(range(len(contrib)), list(names), fontsize=8)
    ax.invert_yaxis()
    ax.axvline(0, color=MUTED, lw=0.6)
    ax_h = max(0.42 * len(contrib) + 0.2, 1.0)
    ax.legend(frameon=False, fontsize=7, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.9 / ax_h))
    ax.set_xlabel("Contributo all'indice (punti scala)")
    if title:
        ax.set_title(title, loc="left")
    return fig
