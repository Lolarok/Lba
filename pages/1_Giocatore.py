import numpy as np
import pandas as pd
import streamlit as st

from lba import boxmetrics as bm
from lba import catalog as K
from lba import insights as I
from lba import plots as P
from lba import ui

ui.page("Giocatore", "👤")
b = ui.load()
mm = ui.sidebar(b)
pl = b["player"]
pcts = I.percentile_frame(pl, "player", ui.qualified(b, mm))
labels = ui.pct_label_map("player")

opts = ui.player_options(b, 0)
sel = st.selectbox("Giocatore", list(opts), index=0, help="Scrivi per cercare. Ordinati per minuti giocati.")
name, team = opts[sel]
r = pl[(pl["player"] == name) & (pl["team"] == team)].iloc[0]
ix = r.name
pc = pcts.loc[ix]

st.title(f"{name}")
st.caption(f"{team} · {int(r['gp'])} partite ({int(r['gs'])} da titolare) · {r['mpg']:.1f} minuti a partita"
           + ("" if r["min"] >= mm else f" · ⚠ sotto i {mm} minuti: percentili poco affidabili"))
ui.chips(I.player_tags(r, pc))

c = st.columns(6)
c[0].metric("Punti", f"{r['pts_pg']:.1f}")
c[1].metric("Rimbalzi", f"{r['reb_pg']:.1f}")
c[2].metric("Assist", f"{r['ast_pg']:.1f}")
c[3].metric("TS%", f"{r['ts']:.1f}")
c[4].metric("USG%", f"{r['usg']:.1f}")
c[5].metric("Net Rtg ind.", f"{r['net_ind']:+.1f}")

t1, t2, t3, t4 = st.tabs(["Punti di forza e debolezza", "Statistiche", "Mappa di tiro", "Impatto"])

# ----------------------------------------------------------------- forza / debolezza
with t1:
    strong, weak = I.strengths_weaknesses(r, pc, "player")
    st.write(I.verdict_text(name, strong, weak))
    a, c2 = st.columns(2)
    with a:
        st.markdown("**Punti di forza**")
        for t, p in strong or [("Nessun indicatore sopra l'80° percentile", 0)]:
            st.markdown(f"<span class='good'>▲</span> {t}", unsafe_allow_html=True)
    with c2:
        st.markdown("**Punti deboli**")
        for t, p in weak or [("Nessun indicatore sotto il 20° percentile", 0)]:
            st.markdown(f"<span class='bad'>▼</span> {t}", unsafe_allow_html=True)
    st.caption(f"Percentili calcolati sui giocatori con almeno {mm} minuti (100 = migliore del campionato; "
               "per le metriche dove 'meno è meglio', come TOV% o Def Rtg, la scala è invertita).")
    cc1, cc2 = st.columns([1, 1])
    with cc1:
        st.pyplot(P.pct_bars(pc, labels, "Migliori e peggiori indicatori"))
    with cc2:
        radar_keys = [k for k in ["ts", "usg", "ast_pct", "tov_pct", "trb_pct", "stl_pct", "blk_pct", "drtg", "on_off"] if k in pc.index and pd.notna(pc[k])]
        series = {name: pc[radar_keys].values}
        other = st.selectbox("Confronta con", ["—"] + [o for o in opts if o != sel], key="cmp")
        if other != "—":
            n2, t2_ = opts[other]
            r2 = pl[(pl["player"] == n2) & (pl["team"] == t2_)].iloc[0]
            series[n2] = pcts.loc[r2.name, radar_keys].values
        st.pyplot(P.radar([labels[k] for k in radar_keys], series, "Profilo (percentili)"))

# ----------------------------------------------------------------- statistiche
with t2:
    s1, s2 = st.columns(2)
    with s1:
        st.markdown("**A partita**")
        pg = pd.DataFrame({"Min": [r["mpg"]], "Pt": [r["pts_pg"]], "Rimb": [r["reb_pg"]], "Ass": [r["ast_pg"]],
                           "Rub": [r["stl_pg"]], "Stop": [r["blk_pg"]], "PP": [r["tov_pg"]], "Falli": [r["pf_pg"]]})
        st.dataframe(pg.round(1), hide_index=True, use_container_width=True)
        st.markdown("**Tiro**")
        sh = pd.DataFrame({"2P": [f"{int(r['fg2m'])}/{int(r['fg2a'])} ({r['fg2_pct']:.1f}%)"],
                           "3P": [f"{int(r['fg3m'])}/{int(r['fg3a'])} ({r['fg3_pct']:.1f}%)"],
                           "TL": [f"{int(r['ftm'])}/{int(r['fta'])} ({r['ft_pct']:.1f}%)"]})
        st.dataframe(sh, hide_index=True, use_container_width=True)
    with s2:
        st.markdown("**Avanzate** (con percentile)")
        keys = ["ts", "efg", "usg", "ortg", "drtg", "ast_pct", "tov_pct", "orb_pct", "drb_pct", "stl_pct", "blk_pct", "stop_pct", "pie", "gmsc_pg", "pir_pg"]
        keys = [k for k in keys if k in pl.columns]
        adv = pd.DataFrame({"Metrica": [K.PLAYER_BY_KEY[k].label for k in keys],
                            "Valore": [ui.fmt("player", k, r[k]) for k in keys],
                            "Percentile": [round(float(pc[k])) if k in pc.index and pd.notna(pc[k]) else None for k in keys]})
        st.dataframe(adv, hide_index=True, use_container_width=True, height=36 * len(keys) + 40)
    st.markdown("**Partita per partita**")
    sc = bm.player_game_scores(b["box"])
    gl = sc[(sc["player"] == name) & (sc["team"] == team) & (sc["min"] > 0)].merge(
        b["trend"][["game_id", "team", "opp", "score", "opp_score", "home"]], on=["game_id", "team"]).merge(
        b["games"][["game_id", "round"]], on="game_id").sort_values("round")
    if len(gl):
        st.pyplot(P.trend_bars(gl["gmsc"].round(1).tolist(), [f"T{int(x)}" for x in gl["round"]], "Game Score", "Rendimento turno per turno"))
        gl["Partita"] = np.where(gl["home"] == 1, "vs ", "@ ") + gl["opp"].map(ui.short) + " " + gl["score"].astype(int).astype(str) + "-" + gl["opp_score"].astype(int).astype(str)
        d = gl[["round", "Partita", "min", "pts", "reb", "ast", "stl", "blk", "tov", "pf", "gmsc", "pir"]].rename(
            columns={"round": "Turno", "min": "Min", "pts": "Pt", "reb": "Rb", "ast": "As", "stl": "Ru", "blk": "St", "tov": "PP", "pf": "Falli", "gmsc": "GmSc", "pir": "Val"})
        st.dataframe(d.round(1), hide_index=True, use_container_width=True)

# ----------------------------------------------------------------- mappa di tiro
with t3:
    ui.need_pbp(b)
    sh = b["shots"]
    mine = sh[(sh["player"] == name) & (sh["team"] == team)]
    if mine.empty:
        st.info("Nessun tiro con coordinate per questo giocatore.")
    else:
        f1, f2 = st.columns([1, 2])
        with f1:
            view = st.radio("Vista", ["Mappa vs lega", "Tiri uno per uno"], key="pview")
            clutch = st.checkbox("Solo clutch (ultimi 5', scarto ≤ 5)")
            kind = st.radio("Tipo di tiro", ["Tutti", "Da due", "Da tre"], horizontal=True)
        if clutch:
            mine = mine[mine["clutch"] == 1]
        if kind != "Tutti":
            mine = mine[mine["shot_type"] == ("2pt" if kind == "Da due" else "3pt")]
        with f2:
            m_ = st.columns(4)
            m_[0].metric("Tiri", f"{len(mine)}")
            m_[1].metric("Punti/tiro", f"{mine['pts_fg'].mean():.2f}" if len(mine) else "–")
            m_[2].metric("Attesi/tiro", f"{mine['xpts'].mean():.2f}" if len(mine) else "–", help="Punti attesi in base alle zone da cui tira (media lega).")
            m_[3].metric("Shot making", f"{(mine['pts_fg'].mean() - mine['xpts'].mean()):+.2f}" if len(mine) else "–", help="Punti per tiro oltre l'atteso.")
        if len(mine):
            if view == "Mappa vs lega":
                st.pyplot(P.shot_bubbles(mine, sh, min_shots=2, title=f"{name}: punti per tiro rispetto alla lega"))
            else:
                st.pyplot(P.shot_scatter(mine, name))
            st.pyplot(P.zone_bars(mine, b["zone_table"]))

# ----------------------------------------------------------------- impatto
with t4:
    ui.need_pbp(b)
    m_ = st.columns(4)
    m_[0].metric("Net Rtg in campo", f"{r['on_net']:+.1f}" if pd.notna(r["on_net"]) else "–")
    m_[1].metric("Net Rtg in panchina", f"{r['off_net']:+.1f}" if pd.notna(r["off_net"]) else "–")
    m_[2].metric("On/Off", f"{r['on_off']:+.1f}" if pd.notna(r["on_off"]) else "–")
    m_[3].metric("Clutch (punti da tiri)", f"{int(r['clutch_pts']) if pd.notna(r['clutch_pts']) else 0}")
    st.caption("On/Off: differenza di Net Rating della squadra con e senza il giocatore. Il campione è piccolo a inizio stagione: "
               "meglio leggerlo con almeno 300 minuti.")
    lu = b["lineups"]
    mine = lu[(lu["team"] == team) & lu["lineup"].str.contains(name, regex=False)].sort_values("min", ascending=False).head(8)
    st.markdown("**Quintetti più usati con lui**")
    if len(mine):
        d = mine[["players", "min", "pts", "opp_pts", "net"]].copy()
        d["players"] = d["players"].map(lambda x: ", ".join(p.split(" ", 1)[-1] for p in x))
        ui.table(d.rename(columns={"players": "Quintetto", "min": "Min", "pts": "Pt", "opp_pts": "Pt sub.", "net": "Net"}), "team",
                 labels={"Quintetto": "Quintetto"})
    pr = b["pairs"]
    if pr is not None and len(pr):
        pp = pr[(pr["team"] == team) & ((pr["p1"] == name) | (pr["p2"] == name))].copy()
        pp["compagno"] = np.where(pp["p1"] == name, pp["p2"], pp["p1"])
        if len(pp):
            st.markdown("**Coppie: con quali compagni funziona meglio**")
            ui.table(pp[["compagno", "min", "ortg", "drtg", "net"]].head(8).rename(columns={"compagno": "Compagno"}), "team",
                     labels={"Compagno": "Compagno"})
