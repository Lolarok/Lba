"""Cronaca e riepilogo di un turno."""
import numpy as np
import pandas as pd

from . import boxmetrics as bm


def _scores(b):
    s = bm.player_game_scores(b["box"])
    return s.merge(b["games"][["game_id", "round", "home_team", "away_team"]], on="game_id")


def results(b, rnd: int) -> pd.DataFrame:
    g = b["games"][b["games"]["round"] == rnd].copy()
    s = _scores(b)
    s = s[s["round"] == rnd].sort_values("gmsc", ascending=False).drop_duplicates("game_id")
    best = s.set_index("game_id")
    g["margin"] = (g["home_score"] - g["away_score"]).abs()
    g["Miglior giocatore"] = g["game_id"].map(lambda i: f"{best.loc[i, 'player']} ({int(best.loc[i, 'pts'])} pt, {int(best.loc[i, 'reb'])} rb, {int(best.loc[i, 'ast'])} as)" if i in best.index else "")
    return g.rename(columns={"home_team": "Casa", "away_team": "Trasferta", "home_score": "Pt casa", "away_score": "Pt trasf.", "margin": "Scarto"})[
        ["game_id", "Casa", "Pt casa", "Pt trasf.", "Trasferta", "Scarto", "Miglior giocatore"]]


def top_performers(b, rnd: int, n: int = 8) -> pd.DataFrame:
    s = _scores(b)
    s = s[(s["round"] == rnd) & (s["min"] >= 8)].sort_values("gmsc", ascending=False).head(n)
    return s[["player", "team", "min", "pts", "reb", "ast", "stl", "blk", "gmsc", "pir"]]


def standings_move(b, rnd: int) -> pd.DataFrame:
    t = b["trend"]
    now = t[t["round"] <= rnd].sort_values("round").groupby("team").tail(1).set_index("team")["cum_net"]
    prev = t[t["round"] < rnd].sort_values("round").groupby("team").tail(1).set_index("team")["cum_net"]
    out = pd.DataFrame({"net_now": now, "net_prev": prev})
    out["rank_now"] = out["net_now"].rank(ascending=False, method="min")
    out["rank_prev"] = out["net_prev"].rank(ascending=False, method="min")
    out["delta_rank"] = out["rank_prev"] - out["rank_now"]
    return out.reset_index()


def bullets(b, rnd: int) -> list:
    out = []
    g = results(b, rnd)
    if g.empty:
        return out
    s = _scores(b)
    s = s[s["round"] == rnd]
    top = s.sort_values("gmsc", ascending=False).iloc[0]
    out.append(f"**Miglior prestazione**: {top['player']} ({top['team']}) con {int(top['pts'])} punti, {int(top['reb'])} rimbalzi e {int(top['ast'])} assist (Game Score {top['gmsc']:.1f}).")
    tri = s.sort_values("fg3m", ascending=False).iloc[0]
    if tri["fg3m"] >= 4:
        out.append(f"**Dalla lunga distanza**: {tri['player']} ({tri['team']}) ha segnato {int(tri['fg3m'])} triple su {int(tri['fg3a'])}.")
    close = g.sort_values("Scarto").iloc[0]
    out.append(f"**Partita più equilibrata**: {close['Casa']} {int(close['Pt casa'])}-{int(close['Pt trasf.'])} {close['Trasferta']} (scarto {int(close['Scarto'])}).")
    big = g.sort_values("Scarto", ascending=False).iloc[0]
    if big["game_id"] != close["game_id"]:
        out.append(f"**Maggior scarto**: {big['Casa']} {int(big['Pt casa'])}-{int(big['Pt trasf.'])} {big['Trasferta']} ({int(big['Scarto'])} punti).")
    t = b["tg"][b["tg"]["round"] == rnd].copy()
    t["net"] = 100 * (t["score"] - t["opp_score"]) / t["poss"]
    bt = t.sort_values("net", ascending=False).iloc[0]
    out.append(f"**Miglior Net Rating del turno**: {bt['team']} ({bt['net']:+.1f} per 100 possessi contro {bt['opp']}).")
    mv = standings_move(b, rnd)
    if (mv["rank_prev"].notna()).any():
        up = mv.sort_values("delta_rank", ascending=False).iloc[0]
        if up["delta_rank"] >= 2:
            out.append(f"**Balzo in avanti**: {up['team']} sale di {int(up['delta_rank'])} posizioni nella graduatoria per Net Rating.")
    return out
