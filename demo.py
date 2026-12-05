"""Generatore di un campionato FITTIZIO ("dati demo").

Serve solo per provare l'app prima di collegare i dati reali LBA: squadre e
giocatori sono inventati e i numeri non descrivono nessuna squadra vera.
Le partite sono simulate possesso per possesso, quindi box score, play-by-play
e quintetti sono coerenti tra loro (utile anche per testare i calcoli).
"""
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C
from .schema import LINEUP_AWAY, LINEUP_HOME

TEAM_NAMES = [f"{n} Basket" for n in (
    "Alfa", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta", "Theta",
    "Iota", "Kappa", "Lambda", "Sigma", "Omega", "Tau", "Omicron", "Pi")]
SURNAMES = ["Rossi", "Bianchi", "Conti", "Greco", "Fabbri", "Moretti", "Gallo", "Costa",
            "Mancini", "Ferri", "Longo", "Marini", "Riva", "Sala", "Vitale", "Neri",
            "Pellegrini", "Orsini", "Basile", "Donati", "Fiore", "Piras", "Sanna", "Testa",
            "Valli", "Zanetti", "Barone", "Caputo", "De Luca", "Esposito", "Ferrara", "Gentile"]
INITIALS = "ABCDEFGILMNPRSTV"
FOREIGN = ["Johnson", "Williams", "Okafor", "Petrovic", "Novak", "Diallo", "Smith", "Brown",
           "Ilic", "Kovac", "Mensah", "Taylor", "Jones", "Reyes", "Martin", "Walker"]


def _make_roster(rng, used):
    plan = ["G"] * 3 + ["W"] * 4 + ["B"] * 4
    roster = []
    for i, pos in enumerate(plan):
        for _ in range(100):
            sn = rng.choice(FOREIGN if i % 3 == 0 else SURNAMES)
            nm = f"{rng.choice(list(INITIALS))}. {sn}"
            if nm not in used:
                used.add(nm)
                break
        base = {"G": (0.45, 0.25, 1.5, 0.4, 1.2, 0.2, 1.25),
                "W": (0.38, 0.30, 0.8, 0.8, 1.0, 0.6, 0.95),
                "B": (0.10, 0.58, 0.5, 1.8, 0.5, 1.8, 0.85)}[pos]
        roster.append(dict(
            name=nm, pos=pos, tp=base[0] * rng.uniform(0.7, 1.3), rim=base[1] * rng.uniform(0.8, 1.2),
            ast=base[2] * rng.uniform(0.6, 1.4), reb=base[3] * rng.uniform(0.7, 1.3),
            stl=base[4] * rng.uniform(0.6, 1.4), blk=base[5] * rng.uniform(0.6, 1.4),
            tov=base[6] * rng.uniform(0.7, 1.3), usage=rng.uniform(0.6, 1.4),
            skill=rng.normal(0, 0.035), tskill=rng.normal(0, 0.04), ftp=np.clip(rng.normal(0.74, 0.08), 0.5, 0.92),
            foul=rng.uniform(0.6, 1.4),
            minw=1.0))
    # starters: 2 G, 2 W, 1 B (primi per indice); la prima G e' la stella
    starters = [0, 1, 3, 4, 7]
    for k, r in enumerate(roster):
        r["starter"] = k in starters
        r["minw"] = 1.0 if r["starter"] else rng.uniform(0.35, 0.7)
    star = roster[starters[int(rng.integers(0, 5))]]
    star["usage"] *= 1.45
    star["skill"] += 0.03
    return roster


def build_league(rng):
    used, teams = set(), []
    for nm in TEAM_NAMES:
        teams.append(dict(name=nm, off=rng.normal(0, 0.03), dfn=rng.normal(0, 0.03),
                          tov_adj=rng.normal(0, 0.012), roster=_make_roster(rng, used)))
    return teams


def schedule(n_teams, rounds):
    """Girone all'italiana (metodo del cerchio); ritorna lista di turni -> [(casa, trasferta)]."""
    idx = list(range(n_teams))
    out = []
    for r in range(rounds):
        pairs = []
        for i in range(n_teams // 2):
            a, b = idx[i], idx[n_teams - 1 - i]
            pairs.append((a, b) if (r + i) % 2 == 0 else (b, a))
        out.append(pairs)
        idx = [idx[0]] + [idx[-1]] + idx[1:-1]
    return out


# ---------------------------------------------------------------- simulazione
ZONE_BASE = {"rim": 0.62, "paint": 0.42, "mid": 0.40, "ab3": 0.355, "c3": 0.39}


def _shot_xy(rng, zone):
    by = C.BASKET_Y
    if zone == "rim":
        for _ in range(20):
            r, th = abs(rng.normal(0.55, 0.4)), rng.uniform(0, np.pi)
            x, y = r * np.cos(th), by + r * np.sin(th)
            if r <= 1.4 and y > 0.35:
                return x, y
        return 0.0, by + 0.5
    if zone == "paint":
        for _ in range(30):
            x, y = rng.uniform(-2.3, 2.3), rng.uniform(1.9, 5.6)
            if np.hypot(x, y - by) > 1.55:
                return x, y
        return 1.0, 3.5
    if zone == "mid":
        for _ in range(30):
            r, th = rng.uniform(2.6, 6.3), rng.uniform(np.radians(8), np.radians(172))
            x, y = r * np.cos(th), by + r * np.sin(th)
            if abs(x) > 2.55 or y > 5.9 or r > 4.5:
                return x, y
        return 4.0, 4.0
    if zone == "c3":
        return float(rng.choice([-1, 1]) * rng.uniform(6.7, 7.3)), rng.uniform(0.4, 2.8)
    r, th = C.THREE_R + abs(rng.normal(0.35, 0.3)), rng.uniform(np.radians(22), np.radians(158))
    return r * np.cos(th), by + r * np.sin(th)


class _Game:
    def __init__(self, gid, home, away, rng):
        self.gid, self.rng = gid, rng
        self.t = {"H": home, "A": away}
        self.score = {"H": 0, "A": 0}
        self.lineup = {"H": [], "A": []}
        self.rows = []
        self.sec = Counter()
        self.stat = defaultdict(Counter)       # (team, player) -> Counter
        self.period, self.clock = 1, float(C.PERIOD_SEC)
        self.started = {}

    # ---- helpers
    def _row(self, side, **kw):
        row = dict(game_id=self.gid, period=self.period, clock=round(self.clock, 1),
                   team=self.t[side]["name"] if side else "", player="", event="other", result="",
                   points=0, shot_type="", x=np.nan, y=np.nan, assist="", block="", steal="",
                   reb_type="", entered="", left="")
        row.update(kw)
        row["home_score"], row["away_score"] = self.score["H"], self.score["A"]
        for i in range(5):
            row[LINEUP_HOME[i]] = self.lineup["H"][i]
            row[LINEUP_AWAY[i]] = self.lineup["A"][i]
        self.rows.append(row)

    def _pick(self, side, key, power=1.0, exclude=()):
        pl = [p for p in self.lineup[side] if p not in exclude]
        w = np.array([self._attr(side, p, key) ** power for p in pl], dtype=float)
        return pl[int(self.rng.choice(len(pl), p=w / w.sum()))]

    def _attr(self, side, name, key):
        for p in self.t[side]["roster"]:
            if p["name"] == name:
                return p[key]
        raise KeyError(name)

    def _adv(self, dt):
        for s in "HA":
            for p in self.lineup[s]:
                self.sec[(s, p)] += dt
        self.clock -= dt

    def _add_pts(self, side, pts):
        other = "A" if side == "H" else "H"
        self.score[side] += pts
        for p in self.lineup[side]:
            self.stat[(side, p)]["pm"] += pts
        for p in self.lineup[other]:
            self.stat[(other, p)]["pm"] -= pts

    def _sample_lineup(self, side, first=False):
        ros = self.t[side]["roster"]
        if first:
            return [p["name"] for p in ros if p["starter"]]
        w = np.array([p["minw"] for p in ros])
        for _ in range(200):
            idx = self.rng.choice(len(ros), 5, replace=False, p=w / w.sum())
            pos = [ros[i]["pos"] for i in idx]
            if pos.count("G") >= 1 and pos.count("B") >= 1 and pos.count("B") <= 3:
                return [ros[i]["name"] for i in idx]
        return [p["name"] for p in ros if p["starter"]]

    def _set_lineups(self, first=False):
        for side in "HA":
            new = self._sample_lineup(side, first)
            if not self.lineup[side]:
                self.lineup[side] = new
                continue
            old = self.lineup[side]
            leaving = [p for p in old if p not in new]
            entering = [p for p in new if p not in old]
            for lv, en in zip(leaving, entering):
                self.lineup[side] = [en if p == lv else p for p in self.lineup[side]]
                self._row(side, event="sub", entered=en, left=lv)

    # ---- singoli eventi
    def _free_throws(self, side, shooter, n):
        other = "A" if side == "H" else "H"
        cont = False
        for k in range(n):
            ftp = self._attr(side, shooter, "ftp")
            made = self.rng.random() < ftp
            self.stat[(side, shooter)]["fta"] += 1
            if made:
                self.stat[(side, shooter)]["ftm"] += 1
                self._add_pts(side, 1)
            self._row(side, player=shooter, event="ft", result="made" if made else "missed", points=1 if made else 0)
            if k == n - 1 and not made:
                cont = self._rebound(side, other, ft=True)
        return cont

    def _rebound(self, off, deff, ft=False):
        """Gestisce il rimbalzo; ritorna True se la squadra in attacco continua il possesso."""
        p_off = 0.12 if ft else 0.27
        if self.rng.random() < p_off:
            pl = self._pick(off, "reb", exclude=())
            self.stat[(off, pl)]["oreb"] += 1
            self._row(off, player=pl, event="rebound", reb_type="off")
            return True
        pl = self._pick(deff, "reb")
        self.stat[(deff, pl)]["dreb"] += 1
        self._row(deff, player=pl, event="rebound", reb_type="def")
        return False

    def possession(self, off):
        rng = self.rng
        deff = "A" if off == "H" else "H"
        O, D = self.t[off], self.t[deff]
        home_adj = 0.012 if off == "H" else 0.0
        first = True
        while self.clock > 0:
            d = float(np.clip(rng.normal(15.5 if first else 8.0, 5.5), 2.5, 24))
            d = min(d, self.clock)
            self._adv(d)
            first = False
            # palla persa
            if rng.random() < 0.135 + O["tov_adj"] - D["tov_adj"] * 0.5:
                pl = self._pick(off, "tov")
                self.stat[(off, pl)]["tov"] += 1
                stl = ""
                if rng.random() < 0.55:
                    stl = self._pick(deff, "stl")
                    self.stat[(deff, stl)]["stl"] += 1
                self._row(off, player=pl, event="turnover", steal=stl)
                return
            # falli non di tiro
            if rng.random() < 0.10:
                fl = self._pick(deff, "foul")
                self.stat[(deff, fl)]["pf"] += 1
                self._row(deff, player=fl, event="foul")
            shooter = self._pick(off, "usage", power=1.2)
            sh = next(p for p in O["roster"] if p["name"] == shooter)
            three = rng.random() < sh["tp"]
            if three:
                zone = "c3" if rng.random() < 0.2 else "ab3"
            else:
                wz = np.array([sh["rim"], 0.22, max(0.05, 1 - sh["rim"] - 0.22)])
                zone = rng.choice(["rim", "paint", "mid"], p=wz / wz.sum())
            x, y = _shot_xy(rng, zone)
            if rng.random() < 0.5:
                x = -x
            pm = ZONE_BASE[zone] + (sh["tskill"] if three else sh["skill"]) + O["off"] - D["dfn"] + home_adj
            pm = float(np.clip(pm, 0.1, 0.8))
            # fallo sul tiro
            if rng.random() < (0.035 if three else 0.13):
                fl = self._pick(deff, "foul")
                self.stat[(deff, fl)]["pf"] += 1
                self.stat[(off, shooter)]["fd"] += 1
                self._row(deff, player=fl, event="foul")
                if rng.random() < 0.28:    # canestro + libero
                    self._record_shot(off, deff, shooter, three, zone, x, y, True)
                    return_cont = self._free_throws(off, shooter, 1)
                    if not return_cont:
                        return
                    continue
                if not self._free_throws(off, shooter, 3 if three else 2):
                    return
                continue
            made = rng.random() < pm
            blocked = ""
            if not made and not three and zone in ("rim", "paint") and rng.random() < 0.10:
                blocked = self._pick(deff, "blk")
                self.stat[(deff, blocked)]["blk"] += 1
                self.stat[(off, shooter)]["blka"] += 1
            self._record_shot(off, deff, shooter, three, zone, x, y, made, blocked)
            if made:
                return
            if not self._rebound(off, deff):
                return

    def _record_shot(self, off, deff, shooter, three, zone, x, y, made, blocked=""):
        key = "fg3" if three else "fg2"
        self.stat[(off, shooter)][key + "a"] += 1
        ast = ""
        if made:
            self.stat[(off, shooter)][key + "m"] += 1
            pts = 3 if three else 2
            if self.rng.random() < (0.8 if three else (0.55 if zone == "rim" else 0.5)):
                others = [p for p in self.lineup[off] if p != shooter]
                w = np.array([self._attr(off, p, "ast") for p in others])
                ast = others[int(self.rng.choice(len(others), p=w / w.sum()))]
                self.stat[(off, ast)]["ast"] += 1
            self._add_pts(off, pts)
        self._row(off, player=shooter, event="shot", result="made" if made else "missed",
                  points=(3 if three else 2) if made else 0, shot_type="3pt" if three else "2pt",
                  x=round(x, 2), y=round(y, 2), assist=ast, block=blocked)

    def play(self):
        self._set_lineups(first=True)
        self.period = 1
        poss = "H" if self.rng.random() < 0.5 else "A"
        start_poss = poss
        while True:
            length = C.PERIOD_SEC if self.period <= 4 else C.OT_SEC
            self.clock = float(length)
            if self.period > 1:
                self._set_lineups(first=self.period == 3)
                poss = start_poss if self.period in (2, 3) and False else poss
            bounds = [length * 0.6, length * 0.3]
            while self.clock > 0:
                self.possession(poss)
                poss = "A" if poss == "H" else "H"
                if bounds and self.clock <= bounds[0]:
                    bounds.pop(0)
                    self._set_lineups()
            if self.period >= 4 and self.score["H"] != self.score["A"]:
                break
            self.period += 1
        return self


def simulate_game(gid, home, away, rng):
    g = _Game(gid, home, away, rng).play()
    box = []
    for side in "HA":
        for p in g.t[side]["roster"]:
            s = g.stat[(side, p["name"])]
            sec = g.sec[(side, p["name"])]
            pts = s["fg2m"] * 2 + s["fg3m"] * 3 + s["ftm"]
            box.append(dict(game_id=gid, team=g.t[side]["name"], player=p["name"],
                            starter=int(p["starter"]), min=round(sec / 60, 2), pts=pts,
                            fg2m=s["fg2m"], fg2a=s["fg2a"], fg3m=s["fg3m"], fg3a=s["fg3a"],
                            ftm=s["ftm"], fta=s["fta"], oreb=s["oreb"], dreb=s["dreb"],
                            ast=s["ast"], tov=s["tov"], stl=s["stl"], blk=s["blk"], pf=s["pf"],
                            fd=s["fd"], blka=s["blka"], pm=s["pm"]))
    return g.rows, box, g.score["H"], g.score["A"]


def generate(rounds=10, seed=7, out_dir: Path = C.DEMO_DIR, start="2026-09-26"):
    rng = np.random.default_rng(seed)
    teams = build_league(rng)
    sched = schedule(len(teams), rounds)
    games, boxes, pbps = [], [], []
    base = pd.Timestamp(start)
    for r, pairs in enumerate(sched, start=1):
        for k, (h, a) in enumerate(pairs):
            gid = f"{r:02d}{k + 1:02d}"
            rows, box, sh, sa = simulate_game(gid, teams[h], teams[a], rng)
            games.append(dict(game_id=gid, round=r, date=(base + pd.Timedelta(days=7 * (r - 1) + (k % 2))).date().isoformat(),
                              home_team=teams[h]["name"], away_team=teams[a]["name"], home_score=sh, away_score=sa))
            boxes += box
            pbps += rows
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(games).to_csv(out_dir / "games.csv", index=False)
    pd.DataFrame(boxes).to_csv(out_dir / "boxscores.csv", index=False)
    pd.DataFrame(pbps).to_csv(out_dir / "pbp.csv", index=False)
    return len(games), len(boxes), len(pbps)


if __name__ == "__main__":
    print(generate())
