import pandas as pd
import streamlit as st

from lba import catalog as K
from lba import plots as P
from lba import recap, ui

ui.page("Panoramica")
b = ui.load()
mm = ui.sidebar(b)
team, player = b["team"], b["player"]

st.title("LBA 2026/27 · Statistiche avanzate")
st.caption(f"Aggiornato fino al turno {b['last_round']} · {b['n_games']} partite giocate. "
           "Pagine nel menu a sinistra: Giocatore, Squadra, Mappe di tiro, Quintetti, Metrics Lab, Turno per turno.")

n = len(team)
c = st.columns(5)
c[0].metric("Punti per squadra", f"{team['pts_pg'].mean():.1f}")
c[1].metric("Pace (poss./40')", f"{team['pace'].mean():.1f}")
c[2].metric("Off Rtg lega", f"{team['ortg'].mean():.1f}")
c[3].metric("eFG% lega", f"{team['efg'].mean():.1f}")
c[4].metric("3PAr lega", f"{team['three_par'].mean():.1f}")

t1, t2, t3, t4 = st.tabs(["Classifica avanzata", "Attacco vs difesa", "Leader giocatori", "Ultimo turno"])

with t1:
    d = team.sort_values("net", ascending=False).reset_index(drop=True)
    d.insert(0, "pos", range(1, len(d) + 1))
    d["rec"] = d["w"].astype(int).astype(str) + "-" + d["l"].astype(int).astype(str)
    cols = ["pos", "team", "rec", "ortg", "drtg", "net", "pace", "efg", "tov_pct", "orb_pct", "ftr", "opp_efg", "opp_tov_pct", "drb_pct"]
    ui.table(d[cols], "team", labels={"pos": "#", "team": "Squadra", "rec": "V-P"}, ints=("pos",), height=36 * (n + 1) + 6)
    st.caption("Net Rating = punti segnati meno subiti per 100 possessi: è la misura più stabile della forza di una squadra.")

with t2:
    fig = P.scatter_labeled(team, "ortg", "drtg", "team", "Off Rtg (più alto = meglio)", "Def Rtg (più basso = meglio)",
                            invert_y=True, title="Attacco vs difesa")
    st.pyplot(fig)
    st.caption("In alto a destra le squadre forti in entrambe le fasi.")

with t3:
    pool = [m for m in K.PLAYER if m.key in player.columns and player[m.key].notna().sum() > 5]
    opts = {f"{m.label}  ·  {m.group}" + ("  ★" if m.new else ""): m for m in pool}
    pick = st.selectbox("Metrica", list(opts), index=list(opts).index(next(k for k in opts if k.startswith("Net Rtg individuale"))) if any(k.startswith("Net Rtg individuale") for k in opts) else 0)
    m = opts[pick]
    d = player[player["min"] >= mm].sort_values(m.key, ascending=not m.higher).head(15)
    d = d[["player", "team", "gp", "mpg", m.key]]
    d.insert(0, "pos", range(1, len(d) + 1))
    ui.table(d, "player", labels={"pos": "#", "player": "Giocatore", "team": "Squadra", "gp": "PG", "mpg": "Min/G"}, ints=("pos", "gp"))
    st.caption(f"{m.desc}  ★ = metrica nuova proposta in questa app. Solo giocatori con almeno {mm} minuti.")

with t4:
    rnd = b["last_round"]
    st.subheader(f"Turno {rnd}")
    for line in recap.bullets(b, rnd):
        st.markdown("- " + line)
    r = recap.results(b, rnd)
    ui.table(r.drop(columns=["game_id"]), "team", ints=("Pt casa", "Pt trasf.", "Scarto"))
