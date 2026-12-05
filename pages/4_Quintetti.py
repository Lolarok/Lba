import pandas as pd
import streamlit as st

from lba import ui

ui.page("Quintetti", "🧩")
b = ui.load()
mm = ui.sidebar(b)
ui.need_pbp(b)
lu, pr = b["lineups"], b["pairs"]

st.title("Quintetti e coppie")
st.caption("Quintetti = i 5 giocatori in campo insieme. Il Net Rating è per 100 possessi. Con pochi minuti i numeri ballano molto: "
           "usa il filtro sui minuti.")

f = st.columns(4)
team = f[0].selectbox("Squadra", ["Tutte"] + sorted(b["team"]["team"]))
minmin = f[1].slider("Minuti minimi", 0, 120, 25, 5)
base = lu if team == "Tutte" else lu[lu["team"] == team]
roster = sorted({p for ps in base["players"] for p in ps})
inc = f[2].multiselect("Con questi giocatori", roster)
exc = f[3].multiselect("Senza questi giocatori", roster)

d = base[base["min"] >= minmin]
for p in inc:
    d = d[d["lineup"].str.contains(p, regex=False)]
for p in exc:
    d = d[~d["lineup"].str.contains(p, regex=False)]

t1, t2 = st.tabs(["Quintetti", "Coppie"])
with t1:
    if d.empty:
        st.warning("Nessun quintetto con questi filtri: abbassa i minuti minimi.")
    else:
        m = st.columns(3)
        m[0].metric("Quintetti", f"{len(d)}")
        best = d.sort_values("net", ascending=False).iloc[0]
        m[1].metric("Miglior Net Rtg", f"{best['net']:+.1f}", help=", ".join(best["players"]))
        m[2].metric("Minuti totali", f"{d['min'].sum():.0f}")
        o = d.sort_values("net", ascending=False).head(25).copy()
        o["Quintetto"] = o["players"].map(lambda x: ", ".join(p.split(" ", 1)[-1] for p in x))
        o["Sq."] = o["team"].map(ui.short)
        ui.table(o[["Sq.", "Quintetto", "min", "pts", "opp_pts", "ortg", "drtg", "net", "efg", "opp_efg"]].rename(
            columns={"min": "Min", "pts": "Pt", "opp_pts": "Pt sub."}), "team",
            labels={"Sq.": "Sq.", "Quintetto": "Quintetto", "Min": "Min", "Pt": "Pt", "Pt sub.": "Pt sub."})
with t2:
    if pr is None or pr.empty:
        st.info("Nessuna coppia calcolabile.")
    else:
        pm_ = st.slider("Minuti minimi insieme", 10, 200, 60, 10)
        p = pr if team == "Tutte" else pr[pr["team"] == team]
        p = p[p["min"] >= pm_]
        if inc:
            p = p[p["p1"].isin(inc) | p["p2"].isin(inc)]
        top = p.sort_values("net", ascending=False)
        st.markdown("**Coppie migliori**")
        ui.table(top.head(10).assign(Coppia=lambda x: x["p1"] + " + " + x["p2"], **{"Sq.": lambda x: x["team"].map(ui.short)})[
            ["Sq.", "Coppia", "min", "ortg", "drtg", "net"]].rename(columns={"min": "Min"}), "team", labels={"Sq.": "Sq.", "Coppia": "Coppia", "Min": "Min"})
        st.markdown("**Coppie peggiori**")
        ui.table(top.tail(10).iloc[::-1].assign(Coppia=lambda x: x["p1"] + " + " + x["p2"], **{"Sq.": lambda x: x["team"].map(ui.short)})[
            ["Sq.", "Coppia", "min", "ortg", "drtg", "net"]].rename(columns={"min": "Min"}), "team", labels={"Sq.": "Sq.", "Coppia": "Coppia", "Min": "Min"})
