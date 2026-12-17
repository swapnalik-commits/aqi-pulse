# AQI Pulse

A live page that puts nearby wildfires, wind, and air quality in one view.

![Los Angeles dashboard: fires, wind, and Stable AQI](docs/images/q1-los-angeles.png)

## What the page shows

The page uses **five plot types** aligned with the course lectures:

| # | Plot type | What it means |
| --- | --- | --- |
| 1 | **Proportional-symbol map** | Fire detections in ~5 days within ~275 km; larger dots are newer; upwind wedge + wind arrow |
| 2 | **Multi-city line chart** | US AQI for Los Angeles, Denver, and Seattle (24 h / month / year) |
| 3 | **Heatmap** | US AQI by city over the chosen window (24 h / month / year) |
| 4 | **Wind rose (polar)** | Wind toward-direction and speed for the selected city (24 h / month / year) |
| 5 | **Violin / KDE** | AQI distribution by city; toggle cities and time window |

The sky band shows the current AQI, health note, and 1-hour trend. **What changed** summarizes fires, wind, and air quality in three lines.

City lives in **Fires and wind** (it drives the map, wind, sky band, and story). Line, heatmap, wind rose, and violin each have their own **Last 24 hours / Last month / Last year** controls. Hover for values; click a city on the line, heatmap, or violin to select it; pin a wind-rose petal; use map filters (all / upwind / newer than 24 h).

Darker map dots are upwind. Fainter dots are older. The same hotspot seen by more than one satellite is drawn once.

## Run it

You need Python 3. Do not open `index.html` as a file. Use the local server.

**Windows**

```powershell
py server.py
```

**Mac**

```bash
python3 server.py
```

Then open [http://127.0.0.1:8000/](http://127.0.0.1:8000/).

### Preview without a NASA key

No `.env` file is required. Without a key, the map shows labeled **DEMO SAMPLE** fire locations so you can try the layout. Wind, air quality, and map tiles still load live.

### Live fire data

1. Request a key from the [NASA FIRMS API page](https://firms.modaps.eosdis.nasa.gov/api).
2. Create a `.env` file in the project root:

```text
MAP_KEY=your_key_here
```

3. Restart the server.

The server keeps the key out of the browser. `.env` is Git-ignored.

## Data

- [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) — VIIRS near-real-time fire detections
- [Open-Meteo Air Quality](https://open-meteo.com/en/docs/air-quality-api) — hourly US AQI
- [Open-Meteo Weather](https://open-meteo.com/en/docs) — wind speed and direction
- [OpenFreeMap](https://openfreemap.org/) — map tiles

## Final report (course deliverable)

- **Report PDF:** [`report/AQI_Pulse_Final_Report.pdf`](report/AQI_Pulse_Final_Report.pdf) (LaTeX source: `report/AQI_Pulse_Final_Report.tex`)
- **Python code for every figure:** `python/generate_all_figures.py`
- **Fixed data used by the report:** `data/` (1 Sep – 15 Oct 2026, real NASA FIRMS and Open-Meteo data)

Reproduce all 8 figures and every number in the report:

```bash
python3 -m pip install -r python/requirements.txt
python3 python/generate_all_figures.py      # writes report/figures/
cd report && latexmk -pdf AQI_Pulse_Final_Report.tex
```

| Fig. | Plot type | Research question |
| --- | --- | --- |
| 1 | Map of fire detections (upwind vs other) | RQ1 |
| 2 | Wind rose (polar bar chart) | RQ1 |
| 3 | Line chart of daily AQI (small multiples) | RQ1 |
| 4 | Scatter plot: upwind detections vs AQI anomaly | RQ1 |
| 5 | Violin plot of hourly AQI | RQ2 |
| 6 | Grouped bar chart: trend-rule backtest | RQ2 |
| 7 | Histogram of detection hour | RQ3 |
| 8 | Heatmap of lagged correlation | RQ3 |

## Write-up

- [Findings](docs/findings.md) — notes from the live dashboard for the three research questions
- [Design notes](docs/design-notes.md) — why the chart, trend rule, and map look this way

## Tests

```bash
node --test                        # dashboard logic (20 tests)
python3 python/test_analysis.py    # report analysis helpers (7 tests)
```

## Course

COMP 6934 group project, Memorial University of Newfoundland.
