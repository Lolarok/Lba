"""Percentili, punti di forza/debolezza e etichette di ruolo."""
import numpy as np
import pandas as pd

from . import catalog as K
from . import config as C


def available(df: pd.DataFrame, scope: str, min_valid: int = 5):
    """Metriche del catalogo presenti nella tabella con abbastanza valori."""
    return [m for m in K.metrics_for(scope) if m.key in df.columns and df[m.key].notna().sum() >= min_valid]


def percentile_frame(df: pd.DataFrame, scope: str, mask=None) -> pd.DataFrame:
    """Percentile 0-100 per ogni metrica (100 = migliore, tenendo conto della direzione).

    `mask` seleziona la popolazione di confronto (es. giocatori con minuti sufficienti);
    chi sta fuori maschera riceve comunque un percentile rispetto a quella popolazione."""
    ref = df if mask is None else df[mask]
    out = pd.DataFrame(index=df.index)
    for m in available(df, scope):
        vals = ref[m.key].dropna().to_numpy()
        if len(vals) < 3:
            continue
        v = df[m.key].to_numpy(dtype=float)
        # percentile "mid-rank" rispetto alla popolazione di riferimento
        below = np.searchsorted(np.sort(vals), v, side="left")
        right = np.searchsorted(np.sort(vals), v, side="right")
        pct = 100 * (below + right) / 2 / len(vals)
        pct = np.where(np.isnan(v), np.nan, pct)
        out[m.key] = pct if m.higher else 100 - pct
    return out


def rank_frame(df: pd.DataFrame, scope: str) -> pd.DataFrame:
    """Posizione in classifica (1 = migliore) per ogni metrica."""
    out = pd.DataFrame(index=df.index)
    for m in available(df, scope, 3):
        out[m.key] = df[m.key].rank(ascending=not m.higher, method="min")
    return out


def strengths_weaknesses(row_vals: pd.Series, pcts: pd.Series, scope: str, ranks: pd.Series = None, n: int = None,
                         top: int = 5, hi: float = C.STRENGTH_PCT, lo: float = C.WEAKNESS_PCT):
    """Elenco (testo, percentile) dei migliori e peggiori indicatori."""
    items = []
    for key, pct in pcts.dropna().items():
        m = K.by_key(scope).get(key)
        if m is None:
            continue
        val = K.fmt(scope, key, row_vals.get(key))
        if scope == "team" and ranks is not None and n:
            where = f"{int(ranks[key])}° su {n}"
        else:
            where = f"{int(min(max(pct, 1), 99))}° percentile"
        items.append((m, val, pct, where))
    items.sort(key=lambda t: -t[2])
    strong = [(f"{m.label}: {val} ({where})", pct) for m, val, pct, where in items if pct >= hi][:top]
    weak = [(f"{m.label}: {val} ({where})", pct) for m, val, pct, where in reversed(items) if pct <= lo][:top]
    return strong, weak


def player_tags(p: pd.Series, pct: pd.Series) -> list[str]:
    """Etichette di ruolo descrittive (solo da percentili sopra la media alta)."""
    g = lambda k: pct.get(k, np.nan)   # noqa: E731
    tags = []
    if g("ast_pct") >= 75:
        tags.append("Playmaker")
    if g("three_par") >= 70 and g("fg3_pct") >= 55:
        tags.append("Tiratore da tre")
    if g("rim_ft_40") >= 75 or g("ftr") >= 80:
        tags.append("Attacca il ferro")
    if g("trb_pct") >= 75:
        tags.append("Rimbalzista")
    if g("blk_pct") >= 75:
        tags.append("Protettore del ferro")
    if g("stl_pct") >= 75 or g("stocks_40") >= 80:
        tags.append("Disturbatore")
    if g("usg") >= 80 and g("ts") >= 60:
        tags.append("Go-to guy efficiente")
    if g("on_off") >= 80:
        tags.append("Alto impatto sul punteggio")
    if g("shot_making") >= 80:
        tags.append("Segna sopra l'atteso")
    return tags


def verdict_text(name: str, strong: list, weak: list) -> str:
    s = ", ".join(t.split(":")[0] for t, _ in strong[:3])
    w = ", ".join(t.split(":")[0] for t, _ in weak[:2])
    bits = []
    if s:
        bits.append(f"{name} eccelle in {s}")
    if w:
        bits.append(f"fatica soprattutto in {w}")
    return "; ".join(bits).capitalize() + "." if bits else ""
