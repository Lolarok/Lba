"""Configurazione centrale dell'app LBA 2026/27."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DEMO_DIR = DATA_DIR / "demo"

SEASON = "2026/27"
PERIOD_SEC = 600          # quarto FIBA: 10 minuti
OT_SEC = 300              # supplementare: 5 minuti
GAME_MIN = 40.0           # minuti regolamentari (per-40)
FT_FACTOR = 0.44          # peso dei tiri liberi nelle possessioni
CLUTCH_SEC = 300          # ultimi 5 minuti
CLUTCH_MARGIN = 5         # scarto massimo (punti)
EARLY_OFFENSE_SEC = 8     # tiro entro 8" dall'inizio possesso = "early offense"

# Geometria campo FIBA (metri). Origine: centro della linea di fondo; y verso metà campo.
COURT_W = 15.0
COURT_HALF = 14.0
BASKET_Y = 1.575
THREE_R = 6.75
CORNER_X = 6.60
LANE_HALF = 2.45
LANE_LEN = 5.80
RA_R = 1.25
FT_R = 1.80

# Soglie per "punti di forza / debolezza"
STRENGTH_PCT = 80
WEAKNESS_PCT = 20
MIN_MINUTES_QUALIFIED = 100   # minuti minimi per entrare nei percentili giocatori (regolabile da UI)
