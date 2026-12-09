"""Elementi comuni a tutte le pagine Streamlit."""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from . import catalog as K
from . import config as C
from . import data as D
from . import insights as I

CSS = """
<style>
.chip{display:inline-block;padding:2px 10px;margin:0 6px 6px 0;border-radius:999px;background:#fff1e6;
      color:#b34700;font-size:0.82rem;border:1px solid #ffd8b5}
.good{color:#2f855a;font-weight:600}.bad{color:#c53030;font-weight:600}
.small{color:#6b7280;font-size:0.85rem}
div[data-testid="stMetricValue"]{font-size:1.5rem}
</style>
"""


def page(title: str, icon: str = "🏀"):
    st.set_page_config(page_title=f"{title} · LBA 2026/27", page_icon=icon, layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)


@st.cache_data(show_spinner="Calcolo le statistiche…")
def _bundle(dir_str: str, sig: str, xy_json: str):
    return D.build(Path(dir_str), json.loads(xy_json))


def load():
    d, is_demo = D.pick_data_dir()
    xy = st.session_state.get("xy_override") or {}
    b = dict(_bundle(str(d), D.data_signature(d), json.dumps(xy, sort_keys=True)))
    b["is_demo"], b["dir"] = is_demo, d
    return b


def sidebar(b):
    """Stato dei dati + soglia minuti per i confronti. Ritorna la soglia."""
    sb = st.sidebar
    sb.markdown("### 🏀 LBA 2026/27")
    if b["is_demo"]:
        sb.warning("**DATI DEMO**: squadre e giocatori sono inventati. Per i dati reali vedi la pagina *Dati e Glossario*.")
    upd = (b.get("config") or {}).get("updated_at")
    sb.caption(f"Dati fino al **turno {b['last_round']}** · {b['n_games']} partite" + (f" · agg. {upd}" if upd else ""))
    if not b["has_pbp"]:
        sb.info("Play-by-play assente: mappe di tiro, quintetti e metriche da possesso sono disattivate.")
    mins = b["player"]["min"]
    default = int(round(0.15 * float(np.percentile(mins, 80)) / 10) * 10) if len(mins) else 50
    sb.markdown("**Confronti tra giocatori**")
    return sb.slider("Minuti minimi giocati", 0, int(max(mins.max(), 100)), default, 10, key="min_min",
                     help="I percentili e gli indici confrontano solo i giocatori con almeno questi minuti.")


def player_options(b, min_min=0):
    p = b["player"].sort_values("min", ascending=False)
    p = p[p["min"] >= min_min]
    return {f"{r.player} · {r.team}": (r.player, r.team) for r in p.itertuples()}


def qualified(b, min_min):
    return b["player"]["min"] >= min_min


def chips(items):
    if items:
        st.markdown("".join(f'<span class="chip">{t}</span>' for t in items), unsafe_allow_html=True)


def _col_fmt(scope, key):
    m = K.by_key(scope).get(key)
    f = m.fmt if m else "{:.1f}"
    return re.sub(r"\{:([^}]*)\}", r"%\1", f)


def table(df: pd.DataFrame, scope: str = "player", labels: dict | None = None, height=None, hide_index=True, ints=()):
    """Mostra una tabella con etichette italiane e formati dal catalogo."""
    cfg = {}
    labels = labels or {}
    for c in df.columns:
        m = K.by_key(scope).get(c)
        lab = labels.get(c) or (m.label if m else c)
        if c in ints or pd.api.types.is_integer_dtype(df[c]):
            cfg[c] = st.column_config.NumberColumn(lab, format="%d")
        elif pd.api.types.is_float_dtype(df[c]):
            cfg[c] = st.column_config.NumberColumn(lab, format=_col_fmt(scope, c), help=(m.desc if m else None))
        else:
            cfg[c] = st.column_config.TextColumn(lab)
    kw = {"height": height} if height else {}
    st.dataframe(df, column_config=cfg, hide_index=hide_index, width="stretch", **kw)


def fmt(scope, key, val):
    return K.fmt(scope, key, val)


def need_pbp(b):
    if not b["has_pbp"]:
        st.info("Questa sezione richiede il play-by-play (`pbp.csv`), non ancora presente nei dati.")
        st.stop()


def short(team: str) -> str:
    return team.replace(" Basket", "")


def pct_label_map(scope):
    return {m.key: m.label for m in K.metrics_for(scope)}
