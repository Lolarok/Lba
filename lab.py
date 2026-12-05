"""Metrics Lab: indici composti ("All-in-One") con pesi scelti dall'utente."""
import json

import numpy as np
import pandas as pd

from . import catalog as K


def standardize(df: pd.DataFrame, keys, scope: str, method: str = "z", ref_mask=None) -> pd.DataFrame:
    """Porta ogni metrica su una scala comparabile; il segno e' girato se 'meglio basso'.

    method: 'z'  = punteggio z (media 0, dev.std. 1), tagliato a +-3
            'pct' = percentile 0-100
            'mm'  = min-max 0-100"""
    ref = df if ref_mask is None else df[ref_mask]
    out = pd.DataFrame(index=df.index)
    for k in keys:
        m = K.by_key(scope)[k]
        v = df[k].astype(float)
        r = ref[k].dropna()
        if method == "z":
            sd = r.std(ddof=0)
            z = (v - r.mean()) / sd if sd > 0 else v * 0
            s = z.clip(-3, 3)
        elif method == "pct":
            srt = np.sort(r.to_numpy())
            lo, hi = np.searchsorted(srt, v.to_numpy(), "left"), np.searchsorted(srt, v.to_numpy(), "right")
            s = pd.Series(100 * (lo + hi) / 2 / max(len(srt), 1), index=df.index)
            s[v.isna()] = np.nan
        else:
            rng = r.max() - r.min()
            s = 100 * (v - r.min()) / rng if rng > 0 else v * 0
            s = s.clip(0, 100)
        out[k] = s if m.higher else (-s if method == "z" else 100 - s)
    return out


def composite(df: pd.DataFrame, weights: dict, scope: str, method: str = "z", ref_mask=None,
              scale_100: bool = True):
    """Calcola l'indice composto. Ritorna (serie indice, contributi per metrica).

    I pesi vengono normalizzati a somma 100%. I valori mancanti di una metrica sono sostituiti
    dalla media della popolazione (contributo neutro); se manca piu' di meta' del peso, l'indice e' NaN."""
    w = {k: float(v) for k, v in weights.items() if v and k in df.columns}
    tot = sum(w.values())
    if tot <= 0:
        return pd.Series(np.nan, index=df.index), pd.DataFrame(index=df.index)
    w = {k: v / tot for k, v in w.items()}
    z = standardize(df, list(w), scope, method, ref_mask)
    missing_w = sum(w[k] * z[k].isna() for k in w)
    neutral = 0.0 if method == "z" else 50.0
    contrib = pd.DataFrame({k: w[k] * z[k].fillna(neutral) for k in w})
    idx = contrib.sum(axis=1)
    idx[missing_w > 0.5] = np.nan
    if scale_100 and method == "z":
        # ricentra: 50 = media lega, +-3 dev.std. pesate -> 0..100 (taglio morbido)
        idx = 50 + idx * (50 / 3)
        contrib = contrib * (50 / 3)
    return idx.clip(0, 100) if scale_100 else idx, contrib


def weights_to_json(name: str, weights: dict, method: str) -> str:
    return json.dumps({"nome": name, "metodo": method, "pesi": weights}, ensure_ascii=False, indent=2)


def weights_from_json(text: str):
    d = json.loads(text)
    return d.get("nome", "Indice"), d.get("metodo", "z"), {k: float(v) for k, v in d.get("pesi", {}).items()}


def validation(df: pd.DataFrame, index: pd.Series, target_cols: dict) -> pd.DataFrame:
    """Correlazione dell'indice con alcune misure di 'impatto vero' (on/off, +/- ecc.)."""
    rows = []
    for label, col in target_cols.items():
        if col in df.columns:
            ok = index.notna() & df[col].notna()
            if ok.sum() >= 8:
                rows.append({"Misura di riferimento": label, "Correlazione": float(np.corrcoef(index[ok], df.loc[ok, col])[0, 1]), "n": int(ok.sum())})
    return pd.DataFrame(rows)
