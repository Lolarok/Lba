import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from lba import catalog as K
from lba import data as D
from lba import plots as P
from lba import schema as S
from lba import shots as SH
from lba import ui

ui.page("Dati e Glossario", "📚")
b = ui.load()
mm = ui.sidebar(b)
d = b["dir"]

st.title("Dati e Glossario")
t1, t2, t3 = st.tabs(["Stato dei dati", "Calibra le coordinate di tiro", "Glossario metriche"])

with t1:
    if b["is_demo"]:
        st.warning("Stai guardando i **dati demo** (campionato inventato). Appena nella cartella `data/` ci sono `games.csv` e "
                   "`boxscores.csv` reali, l'app li usa al posto della demo.")
    else:
        st.success("Dati reali caricati dalla cartella `data/`.")
    games, box, _ = D.load_raw(d)
    c = st.columns(4)
    c[0].metric("Partite", len(games))
    c[1].metric("Righe box score", len(box))
    c[2].metric("Giocatori", box["player"].nunique())
    c[3].metric("Play-by-play", "sì" if b["has_pbp"] else "no")
    rows = []
    for fname, req in (("games.csv", S.GAMES_COLS), ("boxscores.csv", S.BOX_COLS), ("pbp.csv", S.PBP_COLS)):
        fp = d / fname
        if not fp.exists():
            rows.append({"File": fname, "Stato": "assente", "Colonne mancanti": "tutte" if fname != "pbp.csv" else "(opzionale)"})
            continue
        cols = pd.read_csv(fp, nrows=1).columns
        miss = [c for c in req if c not in cols]
        rows.append({"File": fname, "Stato": "ok" if not miss else "incompleto", "Colonne mancanti": ", ".join(miss) or "—"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.markdown("**Controlli di coerenza**")
    tg = b["tg"]
    chk = tg.groupby("game_id").apply(lambda x: abs(x["pts"].sum() - x["score"].sum()), include_groups=False)
    bad = int((chk > 0).sum())
    st.write(f"- Punti dei box score uguali al punteggio finale: **{len(chk) - bad}/{len(chk)}** partite" + ("" if bad == 0 else " ⚠ controlla le altre"))
    mins = tg.groupby("game_id")["min"].sum()
    st.write(f"- Minuti totali per partita (attesi ~400): min {mins.min():.0f}, max {mins.max():.0f}")
    st.markdown("**Formato richiesto**")
    st.code("games.csv:      " + ", ".join(S.GAMES_COLS) + "\nboxscores.csv:  " + ", ".join(S.BOX_COLS) + "  (+ fd, blka, pm opzionali)\n"
            "pbp.csv:        " + ", ".join(S.PBP_COLS) + "  (+ h1..h5, a1..a5 opzionali)", language="text")

with t2:
    if not b["has_pbp"]:
        st.info("Serve il play-by-play.")
    else:
        st.write("Ogni sito misura il campo a modo suo. Qui sotto vedi i punti grezzi del tuo file (a sinistra) e come finiscono sul campo "
                 "(a destra). Regola i valori finché le triple stanno fuori dall'arco e i tiri al ferro vicino al canestro.")
        raw = pd.read_csv(d / "pbp.csv", usecols=lambda c: c in ("event", "x", "y", "shot_type")).query("event == 'shot'").dropna(subset=["x", "y"])
        if raw.empty:
            st.warning("Nel file non ci sono coordinate di tiro.")
        else:
            cur = {**SH.DEFAULT_XY, **(b.get("config") or {}).get("xy", {}), **(b.get("xy") or {})}
            smp = raw.sample(min(2500, len(raw)), random_state=1)
            a1, a2 = st.columns(2)
            xmin = a1.number_input("x minimo", value=float(cur["x_min"] if cur["x_min"] != -7.5 else float(raw["x"].min())))
            xmax = a1.number_input("x massimo", value=float(cur["x_max"] if cur["x_max"] != 7.5 else float(raw["x"].max())))
            ymin = a2.number_input("y minimo", value=float(cur["y_min"] if cur["y_min"] != 0 else float(raw["y"].min())))
            ymax = a2.number_input("y massimo", value=float(cur["y_max"] if cur["y_max"] != 14 else float(raw["y"].max())))
            o = st.columns(4)
            swap = o[0].checkbox("Scambia x e y", value=cur["swap"])
            fx = o[1].checkbox("Specchia sinistra/destra", value=cur["flip_x"])
            fy = o[2].checkbox("Capovolgi fondo/metà campo", value=cur["flip_y"])
            fold = o[3].checkbox("Campo intero → metà campo", value=cur["fold"], help="Se i tiri coprono entrambe le metà campo.")
            cfg = dict(x_min=xmin, x_max=xmax, y_min=ymin, y_max=ymax, swap=swap, flip_x=fx, flip_y=fy, fold=fold)
            nx, ny = SH.normalize_xy(smp["x"], smp["y"], cfg)
            f1, f2 = st.columns(2)
            with f1:
                fig, ax = plt.subplots(figsize=(4.4, 4.4))
                ax.scatter(smp["x"], smp["y"], s=4, alpha=0.4)
                ax.set_title("Grezzo", loc="left")
                ax.set_aspect("equal")
                st.pyplot(fig)
            with f2:
                fig, ax = plt.subplots(figsize=(4.8, 4.4))
                P.draw_court(ax)
                ax.scatter(nx, ny, s=4, alpha=0.4, c=np.where(smp["shot_type"] == "3pt", "#c53030", "#2b6cb0"))
                ax.set_title("Sul campo (rosso = triple)", loc="left")
                st.pyplot(fig)
            if st.button("Applica a tutta l'app"):
                st.session_state["xy_override"] = cfg
                st.rerun()
            st.download_button("⬇ config.json (da salvare in data/ per renderlo permanente)",
                               json.dumps({"xy": cfg}, indent=2).encode(), file_name="config.json")

with t3:
    st.write("★ = metrica nuova proposta in questa app. *Giocatori* e *Squadre* hanno cataloghi separati.")
    for scope, title in (("player", "Giocatori"), ("team", "Squadre")):
        st.markdown(f"### {title}")
        rows = [{"Metrica": m.label + (" ★" if m.new else ""), "Gruppo": m.group,
                 "Meglio": "alto" if m.higher else "basso", "Cosa misura": m.desc,
                 "Richiede PBP": "sì" if m.needs_pbp else ""} for m in K.metrics_for(scope)]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    st.markdown("### Convenzioni di calcolo")
    st.markdown(
        "- **Possessi** = FGA + 0,44 × FTA − OREB + TOV; per le squadre si usa la media dei possessi delle due squadre.\n"
        "- **Pace** = possessi per 40 minuti. **Off/Def Rtg** = punti per 100 possessi.\n"
        "- **Off/Def Rtg individuali**: formule di Dean Oliver (*Basketball on Paper*), calcolate sui totali stagionali.\n"
        "- **Shot Quality** = punti attesi per tiro in base alla zona (media lega); **Shot Making** = punti per tiro reali − attesi.\n"
        "- **Early offense** = possesso con tiro entro 8\" dall'inizio. **Clutch** = ultimi 5' del 4° quarto/supplementari con scarto ≤ 5.\n"
        "- **On/Off** = Net Rating della squadra con il giocatore in campo − senza (richiede almeno 20 minuti senza di lui).\n"
        "- Giocatori trasferiti a stagione in corso compaiono con una riga per squadra.")
