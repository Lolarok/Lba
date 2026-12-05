import numpy as np
import pandas as pd
import streamlit as st

from lba import catalog as K
from lba import insights as I
from lba import lab
from lba import plots as P
from lba import ui

ui.page("Metrics Lab", "🧪")
b = ui.load()
mm = ui.sidebar(b)

st.title("Metrics Lab")
st.caption("Costruisci il tuo indice 'All-in-One': scegli le metriche, dai un peso a ciascuna e guarda la classifica. "
           "Esempio: Off Rtg 25% + STL% 25% + 3PAr 50%.")

scope_label = st.radio("Cosa vuoi classificare?", ["Giocatori", "Squadre"], horizontal=True, key="lab_scope")
scope = "player" if scope_label == "Giocatori" else "team"
df = (b["player"] if scope == "player" else b["team"]).reset_index(drop=True)
avail = I.available(df, scope, 5)
by_key = {m.key: m for m in avail}
SS = st.session_state

TEAM_PRESETS = {
    "Attacco + difesa 50/50": {"ortg": 50, "drtg": 50},
    "Quattro fattori (pesi di Oliver 40/25/20/15)": {"efg": 40, "tov_pct": 25, "orb_pct": 20, "ftr": 15},
}
PRESETS = {k: v for k, v in (K.PRESETS if scope == "player" else TEAM_PRESETS).items()
           if all(x in by_key for x in v)}


def wkey(k):
    return f"w_{scope}_{k}"


def set_recipe(weights: dict, method: str | None = None, name: str | None = None):
    SS[f"lab_sel_{scope}"] = [k for k in weights if k in by_key]
    for k, v in weights.items():
        SS[wkey(k)] = int(round(v))
    if method:
        SS[f"lab_method_{scope}"] = method
    if name:
        SS[f"lab_name_{scope}"] = name


def on_preset():
    p = SS.get(f"lab_preset_{scope}")
    if p in PRESETS:
        set_recipe(PRESETS[p], name=p.split(":")[-1].strip())


# ------------------------------------------------------------ 1. ricetta
st.subheader("1 · Parti da una ricetta (o da zero)")
c1, c2 = st.columns([2, 1])
c1.selectbox("Ricette pronte", ["—"] + list(PRESETS), key=f"lab_preset_{scope}", on_change=on_preset,
             help="Include gli indici 'classici' (PIE, Game Score, Valutazione) e alcune idee di partenza.")
up = c2.file_uploader("Carica una ricetta salvata (.json)", type=["json"], key=f"lab_up_{scope}")
if up is not None:
    tag = f"{up.name}-{up.size}"
    if SS.get("lab_up_seen") != tag:
        try:
            nm, mt, w = lab.weights_from_json(up.getvalue().decode("utf-8"))
            set_recipe(w, mt, nm)
            SS["lab_up_seen"] = tag
            st.rerun()
        except Exception as e:  # noqa: BLE001
            st.error(f"Ricetta non valida: {e}")

SS.setdefault(f"lab_sel_{scope}", [k for k in (["ortg", "stl_pct", "three_par"] if scope == "player" else ["ortg", "drtg"]) if k in by_key])
SS.setdefault(f"lab_method_{scope}", "z")
SS.setdefault(f"lab_name_{scope}", "Il mio indice")

# ------------------------------------------------------------ 2. metriche e pesi
st.subheader("2 · Scegli le metriche e i pesi")
fmt_opt = lambda k: f"{by_key[k].label}  ·  {by_key[k].group}" + ("  ★" if by_key[k].new else "")   # noqa: E731
sel = st.multiselect("Metriche (★ = metriche nuove di questa app)", list(by_key), key=f"lab_sel_{scope}", format_func=fmt_opt)
weights = {}
if not sel:
    st.info("Scegli almeno una metrica.")
    st.stop()
cols = st.columns(2)
for i, k in enumerate(sel):
    m = by_key[k]
    SS.setdefault(wkey(k), 100 // len(sel))
    with cols[i % 2]:
        weights[k] = st.slider(f"{m.label}" + ("  ↓ meno è meglio" if not m.higher else ""), 0, 100, step=5, key=wkey(k), help=m.desc)
tot = sum(weights.values())
if tot <= 0:
    st.warning("Metti almeno un peso maggiore di zero.")
    st.stop()
norm = {k: 100 * v / tot for k, v in weights.items()}
st.caption("Pesi effettivi (normalizzati a 100%): " + " · ".join(f"{by_key[k].label} **{v:.0f}%**" for k, v in norm.items() if v > 0))

c3, c4 = st.columns(2)
name = c3.text_input("Nome dell'indice", key=f"lab_name_{scope}")
method = c4.radio("Come rendere confrontabili le metriche", ["z", "pct", "mm"], key=f"lab_method_{scope}", horizontal=True,
                  format_func=lambda x: {"z": "Punteggio z (consigliato)", "pct": "Percentile", "mm": "Min–Max"}[x])
with st.expander("Come viene calcolato"):
    st.markdown(
        "- Ogni metrica viene resa **comparabile**: *punteggio z* = quante deviazioni standard sopra/sotto la media del campionato; "
        "*percentile* = posizione 0–100; *min–max* = 0 al peggiore, 100 al migliore.\n"
        "- Le metriche dove **meno è meglio** (TOV%, Def Rtg…) vengono invertite automaticamente.\n"
        "- L'indice è la **somma pesata**. Con lo z-score è poi portato su scala 0–100 dove **50 = media** della popolazione.\n"
        "- Solo i giocatori con i minuti minimi scelti nella barra a sinistra entrano nel confronto. "
        "Se mancano dati per una metrica il valore diventa neutro; se manca più di metà del peso, l'indice non viene calcolato.")

# ------------------------------------------------------------ 3. risultati
mask = (df["min"] >= mm) if scope == "player" else pd.Series(True, index=df.index)
idx, contrib = lab.composite(df, weights, scope, method, mask)
res = df.assign(idx=idx)[mask & idx.notna()].sort_values("idx", ascending=False)
res.insert(0, "pos", range(1, len(res) + 1))
st.subheader(f"3 · Classifica: {name}")
if res.empty:
    st.warning("Nessun elemento con dati sufficienti. Abbassa la soglia dei minuti o cambia metriche.")
    st.stop()

top_n = st.slider("Quanti mostrare", 5, min(60, len(res)), min(20, len(res)), 5)
show = res.head(top_n)
key_cols = [k for k in weights if weights[k] > 0]
base_cols = ["pos", "player", "team", "idx"] if scope == "player" else ["pos", "team", "idx"]
view = show[base_cols + key_cols]
lab_map = {"pos": "#", "player": "Giocatore", "team": "Squadra", "idx": name}
ui.table(view, scope, labels=lab_map, ints=("pos",), height=min(36 * len(view) + 40, 720))

ct = contrib.loc[show.index].head(10)
names = (show["player"] if scope == "player" else show["team"]).head(10)
st.pyplot(P.contributions_bar(ct, {k: by_key[k].label for k in key_cols}, names, f"Cosa spinge l'indice: top 10"))

# ------------------------------------------------------------ validazione
st.subheader("4 · L'indice 'funziona'?")
if scope == "player":
    targets = {"On/Off": "on_off", "Net Rtg in campo": "on_net", "Net Rtg individuale": "net_ind", "PIE": "pie",
               "Game Score": "gmsc_pg", "Valutazione": "pir_pg"}
else:
    targets = {"Percentuale vittorie": "win_pct", "Net Rating": "net", "Margine medio": "margin"}
v = lab.validation(df[mask], idx[mask], targets)
if len(v):
    st.dataframe(v.round(2), hide_index=True, use_container_width=True)
    st.caption("Correlazione da -1 a +1 con misure di 'impatto' o di risultato. Attenzione: se nell'indice inserisci già una di queste misure "
               "(es. Off Rtg dentro Net Rtg individuale) la correlazione è in parte automatica. Un buon indice dovrebbe correlare "
               "con On/Off e Net Rating in campo senza esserne composto." if scope == "player" else
               "Per le squadre una buona misura di forza dovrebbe correlare con Net Rating e percentuale vittorie.")
else:
    st.caption("Campione troppo piccolo per la validazione.")

# ------------------------------------------------------------ salva
st.subheader("5 · Salva e condividi")
d1, d2 = st.columns(2)
out = res[base_cols + key_cols].rename(columns={"idx": name})
d1.download_button("⬇ Classifica (CSV)", out.to_csv(index=False).encode("utf-8"), file_name=f"{name.replace(' ', '_')}.csv", mime="text/csv")
d2.download_button("⬇ Ricetta (JSON)", lab.weights_to_json(name, weights, method).encode("utf-8"), file_name=f"ricetta_{name.replace(' ', '_')}.json", mime="application/json")
st.caption("La ricetta JSON si può ricaricare qui sopra in qualsiasi momento: l'app non conserva le tue ricette tra una visita e l'altra.")
