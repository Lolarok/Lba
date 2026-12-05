import pandas as pd
import streamlit as st

from lba import plots as P
from lba import shots as SH
from lba import ui

ui.page("Mappe di tiro", "🎯")
b = ui.load()
mm = ui.sidebar(b)
ui.need_pbp(b)
sh = b["shots"]

st.title("Mappe di tiro")
st.caption("Campo FIBA (metà campo). Ogni cerchio è una cella di 1,1 m: la grandezza indica quanti tiri, il colore se si segna più (rosso) "
           "o meno (blu) della media LBA da lì. Con pochi tiri il colore viene 'ritirato' verso la media per non farsi ingannare dal caso.")

f = st.columns(4)
team = f[0].selectbox("Squadra", ["Tutte"] + sorted(b["team"]["team"]))
pool = sh if team == "Tutte" else sh[(sh["team"] == team) | (sh["opp"] == team)]
side = f[1].radio("Prospettiva", ["Tiri della squadra", "Tiri subiti"], disabled=team == "Tutte")
if team != "Tutte":
    pool = sh[sh["team"] == team] if side == "Tiri della squadra" else sh[sh["opp"] == team]
player = f[2].selectbox("Giocatore", ["Tutti"] + sorted(pool["player"].unique()))
opp = f[3].selectbox("Avversario", ["Tutti"] + sorted((set(pool["opp"]) | set(pool["team"])) - {team}))
g = st.columns(4)
period = g[0].multiselect("Periodo", sorted(pool["period"].unique()), default=[])
clutch = g[1].checkbox("Solo clutch")
kind = g[2].radio("Tipo", ["Tutti", "Due", "Tre"], horizontal=True)
asst = g[3].radio("Assistiti", ["Tutti", "Assistiti", "Non assistiti"], horizontal=True)

d = pool
if player != "Tutti":
    d = d[d["player"] == player]
if opp != "Tutti":
    d = d[(d["opp"] == opp) | (d["team"] == opp)]
if period:
    d = d[d["period"].isin(period)]
if clutch:
    d = d[d["clutch"] == 1]
if kind != "Tutti":
    d = d[d["shot_type"] == ("2pt" if kind == "Due" else "3pt")]
if asst != "Tutti":
    d = d[d["assisted"] == (1 if asst == "Assistiti" else 0)]

if d.empty:
    st.warning("Nessun tiro con questi filtri.")
    st.stop()

m = st.columns(5)
m[0].metric("Tiri", f"{len(d)}")
m[1].metric("FG%", f"{100 * d['made'].mean():.1f}")
m[2].metric("Punti/tiro", f"{d['pts_fg'].mean():.2f}")
m[3].metric("Attesi/tiro", f"{d['xpts'].mean():.2f}")
m[4].metric("Shot making", f"{d['pts_fg'].mean() - d['xpts'].mean():+.2f}")

view = st.radio("Vista", ["Punti/tiro vs lega", "FG% vs lega", "Tiri uno per uno"], horizontal=True)
title = " · ".join(x for x in [team if team != "Tutte" else "LBA", player if player != "Tutti" else ""] if x)
if view == "Tiri uno per uno":
    st.pyplot(P.shot_scatter(d, title))
else:
    st.pyplot(P.shot_bubbles(d, sh, metric="pps" if view.startswith("Punti") else "fg", min_shots=2 if len(d) < 300 else 4, title=title))
st.pyplot(P.zone_bars(d, b["zone_table"]))
z = d.groupby("zone").agg(Tiri=("made", "size"), Segnati=("made", "sum"), PPS=("pts_fg", "mean"), Attesi=("xpts", "mean")).reindex(SH.ZONES).dropna()
z.insert(0, "Zona", [SH.ZONE_LABEL[i] for i in z.index])
z["FG%"] = 100 * z["Segnati"] / z["Tiri"]
st.dataframe(z.round(2).reset_index(drop=True), hide_index=True, use_container_width=True)
