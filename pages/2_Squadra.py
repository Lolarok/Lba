import numpy as np
import pandas as pd
import streamlit as st

from lba import catalog as K
from lba import insights as I
from lba import plots as P
from lba import shots as SH
from lba import ui

ui.page("Squadra", "🛡️")
b = ui.load()
mm = ui.sidebar(b)
tm = b["team"].reset_index(drop=True)
labels = ui.pct_label_map("team")
pcts = I.percentile_frame(tm, "team")
ranks = I.rank_frame(tm, "team")
n = len(tm)

order = tm.sort_values("net", ascending=False)["team"].tolist()
name = st.selectbox("Squadra", order, index=0)
i = tm.index[tm["team"] == name][0]
r, pc, rk = tm.loc[i], pcts.loc[i], ranks.loc[i]

st.title(name)
st.caption(f"{int(r['w'])}-{int(r['l'])} · Net Rating {r['net']:+.1f} ({int(rk['net'])}° su {n}) · "
           f"Attacco {r['ortg']:.1f} ({int(rk['ortg'])}°) · Difesa {r['drtg']:.1f} ({int(rk['drtg'])}°) · Pace {r['pace']:.1f}")

c = st.columns(6)
c[0].metric("Punti fatti", f"{r['pts_pg']:.1f}")
c[1].metric("Punti subiti", f"{r['opp_pts_pg']:.1f}")
c[2].metric("eFG%", f"{r['efg']:.1f}")
c[3].metric("TOV%", f"{r['tov_pct']:.1f}")
c[4].metric("ORB%", f"{r['orb_pct']:.1f}")
c[5].metric("FTr", f"{r['ftr']:.1f}")

tabs = st.tabs(["Punti di forza e debolezza", "Stile di gioco", "Mappe di tiro", "Quintetti", "Roster", "Partite"])

# ---------------------------------------------------------------- forza / debolezza
with tabs[0]:
    strong, weak = I.strengths_weaknesses(r, pc, "team", rk, n, top=6, hi=75, lo=25)
    st.write(I.verdict_text(ui.short(name), strong, weak))
    a, c2 = st.columns(2)
    with a:
        st.markdown("**Punti di forza**")
        for t, p in strong or [("Nessun indicatore nei primi 4 posti", 0)]:
            st.markdown(f"<span class='good'>▲</span> {t}", unsafe_allow_html=True)
    with c2:
        st.markdown("**Punti deboli**")
        for t, p in weak or [("Nessun indicatore negli ultimi 4 posti", 0)]:
            st.markdown(f"<span class='bad'>▼</span> {t}", unsafe_allow_html=True)
    st.markdown("**I quattro fattori** (posizione in campionato)")
    ff = [("Tiro (eFG%)", "efg", "opp_efg"), ("Palle perse (TOV%)", "tov_pct", "opp_tov_pct"),
          ("Rimbalzi (ORB% / DRB%)", "orb_pct", "drb_pct"), ("Liberi (FTr)", "ftr", "opp_ftr")]
    rows = []
    for lab, ko, kd in ff:
        rows.append({"Fattore": lab, "Attacco": f"{r[ko]:.1f}", "Rank att.": int(rk[ko]),
                     "Difesa": f"{r[kd]:.1f}", "Rank dif.": int(rk[kd])})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    cc1, cc2 = st.columns(2)
    with cc1:
        st.pyplot(P.pct_bars(pc, labels, "Migliori e peggiori indicatori", n=16))
    with cc2:
        keys = [k for k in ["efg", "tov_pct", "orb_pct", "ftr", "opp_efg", "opp_tov_pct", "drb_pct", "opp_ftr", "pace"] if k in pc.index and k != "pace"]
        st.pyplot(P.radar([labels[k] for k in keys], {ui.short(name): pc[keys].values}, "Profilo (100 = migliore)"))

# ---------------------------------------------------------------- stile
with tabs[1]:
    ui.need_pbp(b)
    st.caption("★ Metriche nuove costruite dai possessi del play-by-play.")
    keys = [("pace", "Pace"), ("avg_poss_sec", "Durata possesso (s)"), ("early_rate", "Early offense % ★"),
            ("early_ppp", "PPP in transizione ★"), ("halfcourt_ppp", "PPP a difesa schierata ★"),
            ("pts_off_tov_pg", "Punti da palle perse ★"), ("opp_pts_off_tov_pg", "Concessi da palle perse ★"),
            ("pts_2nd_pg", "Punti da 2ª opportunità ★"), ("opp_pts_2nd_pg", "2ª opportunità concesse ★"),
            ("run_for", "Parziale max fatto ★"), ("run_against", "Parziale max subito ★")]
    rows = []
    for k, lab in keys:
        m = K.TEAM_BY_KEY.get(k)
        rows.append({"Metrica": lab, "Valore": ui.fmt("team", k, r[k]), "Rank": int(rk[k]) if k in rk and pd.notna(rk[k]) else None,
                     "Lega": ui.fmt("team", k, tm[k].mean())})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=36 * len(rows) + 40)
    q1, q2 = st.columns(2)
    with q1:
        qs = [x for x in ["Q1", "Q2", "Q3", "Q4"] if x in tm.columns]
        st.pyplot(P.trend_bars([r[x] for x in qs], qs, "Margine medio", "Margine medio per quarto"))
    with q2:
        st.markdown("**Clutch** (ultimi 5', scarto ≤ 5)")
        st.metric("Record in partite punto a punto", f"{int(r['clutch_w'])}-{int(r['clutch_l'])}")
        st.metric("Net Rating clutch", ui.fmt("team", "clutch_net", r["clutch_net"]) if pd.notna(r["clutch_net"]) else "–",
                  help=f"Su {int(r['clutch_poss']) if pd.notna(r['clutch_poss']) else 0} possessi: campione molto piccolo, da leggere con cautela.")

# ---------------------------------------------------------------- mappe
with tabs[2]:
    ui.need_pbp(b)
    sh = b["shots"]
    att, dif = sh[sh["team"] == name], sh[sh["opp"] == name]
    m_ = st.columns(4)
    m_[0].metric("Shot Quality (att.)", f"{r['off_xpps']:.2f}", help="Punti attesi per tiro dalle zone scelte.")
    m_[1].metric("Shot Making (att.)", f"{r['off_shot_making']:+.2f}")
    m_[2].metric("Shot Quality concessa", f"{r['def_xpps']:.2f}")
    m_[3].metric("Shot Making avversari", f"{r['def_shot_making']:+.2f}")
    view = st.radio("Mappa", ["Attacco", "Difesa (tiri subiti)"], horizontal=True)
    sel = att if view == "Attacco" else dif
    st.pyplot(P.shot_bubbles(sel, sh, min_shots=3, title=("Attacco: " if view == "Attacco" else "Tiri concessi: ") + name))
    # distribuzione per zona
    z = lambda d: d["zone"].map(SH.ZONE_GROUP).value_counts(normalize=True) * 100   # noqa: E731
    dist = pd.DataFrame({"Squadra": z(sel), "Lega": z(sh)}).reindex(["Ferro", "Area", "Media", "Angolo", "Tripla"]).round(1)
    st.markdown("**Dove tira (% dei tiri)**")
    st.dataframe(dist.reset_index().rename(columns={"index": "Zona"}), hide_index=True, use_container_width=True)
    st.pyplot(P.zone_bars(sel, b["zone_table"]))

# ---------------------------------------------------------------- quintetti
with tabs[3]:
    ui.need_pbp(b)
    lu = b["lineups"]
    mine = lu[lu["team"] == name]
    minmin = st.slider("Minuti minimi del quintetto", 0, int(max(mine["min"].max(), 10)), min(20, int(mine["min"].max())), 5)
    d = mine[mine["min"] >= minmin].sort_values("min", ascending=False).head(15).copy()
    d["Quintetto"] = d["players"].map(lambda x: ", ".join(p.split(" ", 1)[-1] for p in x))
    ui.table(d[["Quintetto", "min", "pts", "opp_pts", "ortg", "drtg", "net", "efg", "opp_efg"]].rename(
        columns={"min": "Min", "pts": "Pt", "opp_pts": "Pt sub."}), "team",
        labels={"Quintetto": "Quintetto", "Min": "Min", "Pt": "Pt", "Pt sub.": "Pt sub."})
    st.caption("Net Rating dei quintetti con pochi minuti è molto instabile: guarda soprattutto i più usati.")

# ---------------------------------------------------------------- roster
with tabs[4]:
    pl = b["player"]
    d = pl[pl["team"] == name].sort_values("min", ascending=False)
    cols = [c for c in ["player", "gp", "mpg", "pts_pg", "reb_pg", "ast_pg", "ts", "usg", "ortg", "drtg", "on_off", "pie"] if c in d.columns]
    ui.table(d[cols], "player", labels={"player": "Giocatore", "gp": "PG", "mpg": "Min/G", "pts_pg": "Pt", "reb_pg": "Rb", "ast_pg": "As"}, ints=("gp",))
    st.pyplot(P.trend_bars(d["mpg"].round(1).tolist(), [s.split(" ", 1)[-1][:8] for s in d["player"]], "Minuti a partita", "Distribuzione minuti", zero_line=False))

# ---------------------------------------------------------------- partite
with tabs[5]:
    t = b["trend"][b["trend"]["team"] == name].sort_values("round")
    t = t.assign(margin=t["score"] - t["opp_score"])
    st.pyplot(P.trend_bars(t["margin"].tolist(), [f"T{int(x)}" for x in t["round"]], "Scarto", "Scarto per partita"))
    d = t.assign(Partita=np.where(t["home"] == 1, "vs ", "@ ") + t["opp"].map(ui.short),
                 Esito=np.where(t["win"] == 1, "V", "P"), Punteggio=t["score"].astype(int).astype(str) + "-" + t["opp_score"].astype(int).astype(str))
    st.dataframe(d[["round", "Partita", "Esito", "Punteggio", "net_game", "cum_net"]].rename(
        columns={"round": "Turno", "net_game": "Net Rtg gara", "cum_net": "Net Rtg stagione"}).round(1), hide_index=True, use_container_width=True)
