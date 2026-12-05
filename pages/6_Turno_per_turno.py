import pandas as pd
import streamlit as st

from lba import plots as P
from lba import recap, ui

ui.page("Turno per turno", "📅")
b = ui.load()
mm = ui.sidebar(b)

st.title("Turno per turno")
rounds = sorted(b["games"]["round"].dropna().astype(int).unique())
rnd = st.select_slider("Turno", options=rounds, value=rounds[-1]) if len(rounds) > 1 else rounds[0]

st.subheader("Cronaca automatica")
for line in recap.bullets(b, int(rnd)):
    st.markdown("- " + line)

st.subheader("Risultati")
r = recap.results(b, int(rnd))
ui.table(r.drop(columns=["game_id"]), "team", ints=("Pt casa", "Pt trasf.", "Scarto"))

st.subheader("Migliori prestazioni")
tp = recap.top_performers(b, int(rnd))
ui.table(tp, "player", labels={"player": "Giocatore", "team": "Squadra", "min": "Min", "pts": "Pt", "reb": "Rb", "ast": "As",
                               "stl": "Ru", "blk": "St", "gmsc": "Game Score", "pir": "Valutazione"})

st.subheader("Andamento della stagione")
tr = b["trend"]
teams = sorted(tr["team"].unique())
hl = st.selectbox("Evidenzia squadra", ["—"] + teams)
st.pyplot(P.lines(tr, "round", "cum_net", "team", highlight=None if hl == "—" else hl,
                  ylabel="Net Rating cumulato", title="Net Rating dopo ogni turno"))

mv = recap.standings_move(b, int(rnd))
mv = mv[mv["rank_prev"].notna()].sort_values("delta_rank", ascending=False)
if len(mv):
    st.subheader("Chi sale e chi scende (graduatoria per Net Rating)")
    d = mv.assign(Squadra=mv["team"], Posizione=mv["rank_now"].astype(int), Variazione=mv["delta_rank"].astype(int),
                  **{"Net Rtg": mv["net_now"]})[["Squadra", "Posizione", "Variazione", "Net Rtg"]]
    st.dataframe(d.round(1), hide_index=True, use_container_width=True)
