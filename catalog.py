"""Catalogo delle metriche: unica fonte per etichette, direzione (meglio alto/basso),
formato e descrizione. Usato da pagine, punti di forza/debolezza e Metrics Lab."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    group: str
    desc: str
    fmt: str = "{:.1f}"
    higher: bool = True
    new: bool = False        # metrica "nuova" proposta per questa app
    needs_pbp: bool = False


def _m(*a, **k):
    return Metric(*a, **k)


PLAYER = [
    # --- Realizzazione
    _m("pts_40", "Punti/40'", "Realizzazione", "Punti segnati ogni 40 minuti."),
    _m("ts", "TS%", "Realizzazione", "True Shooting %: efficienza al tiro includendo triple e liberi.", "{:.1f}"),
    _m("efg", "eFG%", "Realizzazione", "Percentuale effettiva dal campo (la tripla vale 1,5)."),
    _m("fg2_pct", "2P%", "Realizzazione", "Percentuale da due."),
    _m("fg3_pct", "3P%", "Realizzazione", "Percentuale da tre."),
    _m("ft_pct", "TL%", "Realizzazione", "Percentuale ai tiri liberi."),
    _m("three_par", "3PAr", "Stile di tiro", "Quota dei tiri dal campo che sono triple (3PA/FGA)."),
    _m("ftr", "FTr", "Stile di tiro", "Tiri liberi tentati per tiro dal campo (FTA/FGA x 100)."),
    _m("usg", "USG%", "Realizzazione", "Percentuale di possessi di squadra chiusi dal giocatore quando e' in campo."),
    _m("ortg", "Off Rtg", "Realizzazione", "Offensive Rating individuale (Dean Oliver): punti prodotti per 100 possessi."),
    # --- Nuove (PBP)
    _m("xpps", "Shot Quality", "Qualita' del tiro", "Punti attesi per tiro in base alla zona da cui tira (media lega). Alto = tiri facili.", "{:.2f}", new=True, needs_pbp=True),
    _m("shot_making", "Shot Making", "Qualita' del tiro", "Punti per tiro segnati meno punti attesi dalla zona: chi segna piu' del previsto.", "{:+.2f}", new=True, needs_pbp=True),
    _m("rim_ft_40", "Pressione al ferro/40'", "Stile di tiro", "Tiri al ferro + 0,44 liberi tentati ogni 40 minuti: quanto attacca il canestro.", "{:.1f}", new=True, needs_pbp=True),
    _m("rim_share", "% tiri al ferro", "Stile di tiro", "Quota dei tiri presi al ferro.", needs_pbp=True),
    _m("ast_share", "% canestri assistiti", "Stile di tiro", "Quota dei canestri dal campo ricevuti su assist (alto = dipende dai compagni).", needs_pbp=True),
    # --- Playmaking
    _m("ast_pct", "AST%", "Playmaking", "Percentuale dei canestri dei compagni assistiti quando e' in campo."),
    _m("ast_40", "Assist/40'", "Playmaking", "Assist ogni 40 minuti."),
    _m("tov_pct", "TOV%", "Playmaking", "Palle perse per 100 possessi individuali (meglio basso).", higher=False),
    _m("ast_to", "AST/TOV", "Playmaking", "Rapporto assist / palle perse.", "{:.2f}"),
    # --- Rimbalzi
    _m("orb_pct", "ORB%", "Rimbalzi", "Percentuale di rimbalzi offensivi catturati quando e' in campo."),
    _m("drb_pct", "DRB%", "Rimbalzi", "Percentuale di rimbalzi difensivi catturati quando e' in campo."),
    _m("trb_pct", "TRB%", "Rimbalzi", "Percentuale di rimbalzi totali."),
    _m("reb_40", "Rimbalzi/40'", "Rimbalzi", "Rimbalzi ogni 40 minuti."),
    # --- Difesa
    _m("drtg", "Def Rtg", "Difesa", "Defensive Rating individuale (Oliver): punti concessi per 100 possessi (meglio basso).", higher=False),
    _m("stl_pct", "STL%", "Difesa", "Percentuale di possessi avversari che finiscono con una sua palla recuperata."),
    _m("blk_pct", "BLK%", "Difesa", "Percentuale di tiri da due avversari stoppati."),
    _m("stop_pct", "Stop%", "Difesa", "Percentuale di possessi difensivi chiusi con uno 'stop' (Oliver)."),
    _m("stocks_40", "Stocks/40'", "Difesa", "Palle rubate + stoppate ogni 40 minuti."),
    _m("pf_40", "Falli/40'", "Difesa", "Falli commessi ogni 40 minuti (meglio basso).", higher=False),
    # --- Impatto
    _m("pie", "PIE", "Impatto", "Player Impact Estimate: quota del 'totale' della partita prodotta dal giocatore."),
    _m("gmsc_pg", "Game Score", "Impatto", "Game Score di Hollinger, media a partita."),
    _m("pir_pg", "Valutazione", "Impatto", "Valutazione/PIR (stile FIBA), media a partita."),
    _m("net_ind", "Net Rtg individuale", "Impatto", "Off Rtg - Def Rtg individuali."),
    _m("on_net", "Net Rtg in campo", "Impatto", "Net rating della squadra quando e' in campo.", new=True, needs_pbp=True),
    _m("on_off", "On/Off", "Impatto", "Net rating squadra con lui in campo meno net rating senza di lui.", "{:+.1f}", new=True, needs_pbp=True),
]

TEAM = [
    _m("ortg", "Off Rtg", "Attacco", "Punti segnati per 100 possessi."),
    _m("drtg", "Def Rtg", "Difesa", "Punti subiti per 100 possessi (meglio basso).", higher=False),
    _m("net", "Net Rtg", "Generale", "Differenza tra Off Rtg e Def Rtg.", "{:+.1f}"),
    _m("pace", "Pace", "Stile", "Possessi per 40 minuti."),
    _m("efg", "eFG%", "Attacco", "Percentuale effettiva dal campo."),
    _m("ts", "TS%", "Attacco", "True shooting %."),
    _m("tov_pct", "TOV%", "Attacco", "Palle perse per 100 possessi (meglio basso).", higher=False),
    _m("orb_pct", "ORB%", "Attacco", "Rimbalzi offensivi sul totale disponibile."),
    _m("ftr", "FTr", "Attacco", "Tiri liberi per tiro dal campo."),
    _m("three_par", "3PAr", "Stile", "Quota di tiri da tre."),
    _m("fg3_pct", "3P%", "Attacco", "Percentuale da tre."),
    _m("fg2_pct", "2P%", "Attacco", "Percentuale da due."),
    _m("ft_pct", "TL%", "Attacco", "Percentuale ai liberi."),
    _m("ast_pct", "AST%", "Attacco", "Canestri assistiti sul totale dei canestri dal campo."),
    _m("opp_efg", "eFG% avversari", "Difesa", "eFG% concesso (meglio basso).", higher=False),
    _m("opp_tov_pct", "TOV% forzate", "Difesa", "Palle perse forzate per 100 possessi avversari."),
    _m("drb_pct", "DRB%", "Difesa", "Rimbalzi difensivi sul totale disponibile."),
    _m("opp_ftr", "FTr avversari", "Difesa", "Liberi concessi per tiro avversario (meglio basso).", higher=False),
    _m("opp_three_par", "3PAr avversari", "Difesa", "Quota di triple concesse (meglio basso).", higher=False),
    _m("stl_pct", "STL%", "Difesa", "Rubate per 100 possessi."),
    _m("blk_pct", "BLK%", "Difesa", "Tiri da due avversari stoppati."),
    # nuove, dal play-by-play
    _m("off_xpps", "Shot Quality (att.)", "Qualita' del tiro", "Punti attesi per tiro creati dall'attacco (zone di tiro).", "{:.2f}", new=True, needs_pbp=True),
    _m("off_shot_making", "Shot Making (att.)", "Qualita' del tiro", "Punti per tiro oltre l'atteso (attacco).", "{:+.2f}", new=True, needs_pbp=True),
    _m("def_xpps", "Shot Quality concessa", "Qualita' del tiro", "Punti attesi per tiro concessi agli avversari (meglio basso).", "{:.2f}", higher=False, new=True, needs_pbp=True),
    _m("def_shot_making", "Shot Making avversari", "Qualita' del tiro", "Punti per tiro oltre l'atteso degli avversari (meglio basso).", "{:+.2f}", higher=False, new=True, needs_pbp=True),
    _m("off_rim_share", "% tiri al ferro", "Stile", "Quota di tiri al ferro.", needs_pbp=True),
    _m("off_corner3_share", "% tiri da tripla d'angolo", "Stile", "Quota di tiri dalle triple d'angolo.", needs_pbp=True),
    _m("def_rim_share", "% tiri al ferro concessi", "Difesa", "Quota di tiri al ferro concessi (meglio basso).", higher=False, needs_pbp=True),
    _m("early_rate", "Early offense %", "Stile", "Possessi con tiro entro 8\" dall'inizio: gioco in transizione/primo tempo.", new=True, needs_pbp=True),
    _m("early_ppp", "PPP early offense", "Attacco", "Punti per possesso nei possessi in transizione.", "{:.2f}", new=True, needs_pbp=True),
    _m("halfcourt_ppp", "PPP a difesa schierata", "Attacco", "Punti per possesso nei possessi lunghi (oltre 8\").", "{:.2f}", new=True, needs_pbp=True),
    _m("pts_off_tov_pg", "Punti da palle perse", "Attacco", "Punti segnati a partita dopo palle perse avversarie.", new=True, needs_pbp=True),
    _m("opp_pts_off_tov_pg", "Punti concessi da palle perse", "Difesa", "Punti subiti a partita dopo proprie palle perse (meglio basso).", higher=False, new=True, needs_pbp=True),
    _m("pts_2nd_pg", "Punti da 2a opportunita'", "Attacco", "Punti segnati a partita dopo rimbalzo offensivo.", new=True, needs_pbp=True),
    _m("opp_pts_2nd_pg", "2a opportunita' concesse", "Difesa", "Punti subiti dopo rimbalzo offensivo avversario (meglio basso).", higher=False, new=True, needs_pbp=True),
    _m("avg_poss_sec", "Durata possesso (s)", "Stile", "Secondi medi di un possesso.", needs_pbp=True),
    _m("run_for", "Parziale max fatto", "Stile", "Serie massima di punti consecutivi (media a partita).", new=True, needs_pbp=True),
    _m("run_against", "Parziale max subito", "Difesa", "Serie massima subita (meglio basso).", higher=False, new=True, needs_pbp=True),
]

PLAYER_BY_KEY = {m.key: m for m in PLAYER}
TEAM_BY_KEY = {m.key: m for m in TEAM}

# Indici "classici" preconfezionati per il Metrics Lab (pesi sui valori standardizzati)
PRESETS = {
    "Esempio: Off Rtg 25% + STL% 25% + 3PAr 50%": {"ortg": 25, "stl_pct": 25, "three_par": 50},
    "Two-way equilibrato": {"ortg": 20, "ts": 15, "usg": 10, "drtg": 20, "stop_pct": 15, "drb_pct": 10, "tov_pct": 10},
    "Playmaker moderno": {"ast_pct": 35, "ast_to": 15, "tov_pct": 15, "ts": 15, "usg": 10, "stl_pct": 10},
    "Lungo di impatto": {"drb_pct": 20, "orb_pct": 15, "blk_pct": 20, "rim_ft_40": 15, "ts": 20, "drtg": 10},
    "3&D": {"fg3_pct": 25, "three_par": 15, "ts": 15, "stl_pct": 15, "drtg": 20, "tov_pct": 10},
    "Classico: PIE": {"pie": 100},
    "Classico: Game Score": {"gmsc_pg": 100},
    "Classico: Valutazione (PIR)": {"pir_pg": 100},
    "Impatto sul punteggio": {"on_off": 40, "net_ind": 30, "pie": 30},
}


def metrics_for(scope: str):
    return PLAYER if scope == "player" else TEAM


def by_key(scope: str):
    return PLAYER_BY_KEY if scope == "player" else TEAM_BY_KEY


def fmt(scope: str, key: str, value) -> str:
    import math
    m = by_key(scope).get(key)
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    return (m.fmt if m else "{:.1f}").format(value)
