# LBA 2026/27 · Statistiche avanzate

App Streamlit per la sola Serie A di basket (LBA), stagione 2026/27.

**Pagine:** Panoramica · Giocatore · Squadra · Mappe di tiro · Quintetti · Metrics Lab · Turno per turno · Dati e Glossario.

Finché in `data/` non ci sono i dati reali, l'app mostra un **campionato demo inventato** (con un avviso a sinistra), così puoi provarla subito.

## Come metterla online (senza terminale)

1. **GitHub**: crea un account su github.com, poi *New repository* (pubblico). Premi *Add file → Upload files* e trascina dentro **tutto il contenuto di questa cartella** (comprese `.github`, `lba`, `pages`, `scripts`, `data`). *Commit changes*.
2. **Streamlit**: vai su share.streamlit.io, accedi con GitHub, *Create app* → scegli il repository, branch `main`, file `app.py` → *Deploy*. Ottieni un link pubblico.
3. **Aggiornamento automatico**: nel repository apri la scheda *Actions*, abilita i workflow, apri *Aggiorna dati LBA* → *Run workflow*. Da quel momento gira ogni giorno alle 07:30 UTC, scarica i CSV pubblici di [martinig94/lba-2627-data](https://github.com/martinig94/lba-2627-data), li converte con `scripts/build_data_martinig.py` e salva in `data/`. Streamlit si aggiorna da solo a ogni salvataggio.

## ⚠ Cosa non è stato verificato

La sandbox in cui è stata costruita l'app non può raggiungere il sito della LBA, quindi:

- **Dati di terzi, solo uso personale.** La fonte è raccolta da un altro autore dall'API non documentata di legabasket.it e non dichiara una licenza. Prima di pubblicare l'app o usarla sul sito di notizie serve verificare i diritti. Le coordinate dei tiri sono calibrate in `data/config.json` (pagina *Mappe di tiro*).
- **Le coordinate dei tiri** possono usare un sistema diverso dal campo FIBA in metri: la pagina *Dati e Glossario → Calibra le coordinate* le sistema con pochi clic.
- Tutto il resto (calcoli, grafici, pagine) è stato provato sui dati demo: box score, possessi e quintetti tornano tra loro (punti, minuti, +/-).

## Formato dei dati (cartella `data/`)

`games.csv`, `boxscores.csv`, `pbp.csv` (opzionale: senza, mappe/quintetti/clutch si disattivano). Colonne esatte nella pagina *Dati e Glossario*.

## Metrics Lab

Scegli le metriche (anche le nuove ★), assegna i pesi, scegli come renderle confrontabili (z-score, percentile, min-max) e ottieni la classifica con il contributo di ogni metrica. Pesi normalizzati a 100%; le metriche "meno è meglio" sono invertite da sole. Le ricette si salvano/caricano in JSON.

## Prova in locale (facoltativo)

```
pip install -r requirements.txt
python -m lba.demo          # rigenera i dati demo
streamlit run app.py
python tests/smoke_pages.py # prova tutte le pagine senza browser
```
