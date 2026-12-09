"""Esegue ogni pagina con Streamlit finto su dati demo e verifica che non sollevi errori.
Uso: python tests/smoke_pages.py"""
import runpy
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import fake_streamlit as F  # noqa: E402

F.install()

def _last_team():
    from lba import data as D
    import pandas as pd
    g = pd.read_csv(D.pick_data_dir()[0] / "games.csv")
    return sorted(set(g["home_team"]) | set(g["away_team"]))[-1]


PAGES = ["app.py"] + sorted(str(p.relative_to(ROOT)) for p in (ROOT / "pages").glob("*.py"))
SCENARIOS = [
    ("base", {}),
    ("giocatore ultimo", {"Giocatore": -1}),
    ("lab squadre", {"Cosa vuoi classificare?": "Squadre"}),
    ("lab ricetta", {"Ricette pronte": "Two-way equilibrato"}),
    ("squadra altra", {"Squadra": _last_team()}),
]


def run(page, ov):
    F.SS.clear()
    F.OVERRIDES.clear()
    F.OVERRIDES.update(ov)
    try:
        runpy.run_path(str(ROOT / page), run_name="__main__")
    except F.Stop:
        pass


failed = 0
for name, ov in SCENARIOS:
    for page in PAGES:
        ov2 = dict(ov)
        if "Giocatore" in ov and "1_Giocatore" in page:
            import pandas as pd
            from lba import data as D, config as C
            b = D.build(D.pick_data_dir()[0])
            p = b["player"].sort_values("min")
            ov2["Giocatore"] = f"{p.iloc[0]['player']} · {p.iloc[0]['team']}"
        if "Giocatore" in ov and "1_Giocatore" not in page:
            continue
        if "Cosa vuoi classificare?" in ov and "5_Metrics" not in page:
            continue
        if "Ricette pronte" in ov and "5_Metrics" not in page:
            continue
        if "Squadra" in ov and "2_Squadra" not in page:
            continue
        before = F.CALLS["pyplot"]
        try:
            run(page, ov2)
            print(f"OK   [{name}] {page}  (grafici: {F.CALLS['pyplot'] - before})")
        except Exception:
            failed += 1
            print(f"FAIL [{name}] {page}")
            traceback.print_exc()
print("\nRISULTATO:", "tutto ok" if not failed else f"{failed} pagine con errori")
sys.exit(1 if failed else 0)
