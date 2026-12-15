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

## Write-up

- [Findings](docs/findings.md) — answers to the three research questions
- [Design notes](docs/design-notes.md) — why the chart, trend rule, and map look this way
- [Brightspace checklist](docs/brightspace-checklist.md) — how to package the Dropbox upload

## Tests

```bash
node --test
```

## Course

COMP 6934 group project, Memorial University of Newfoundland.
