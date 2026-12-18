# AQI Pulse

Wildfires, wind, and air quality for Los Angeles, Denver, and Seattle.
COMP 6934 – Introduction to Data Visualization, Memorial University of Newfoundland (Fall 2026)

![AQI Pulse dashboard](docs/images/dashboard.png)

The project has two parts: a live dashboard, and a final report where we use 45 days of saved data and eight Python figures to answer our research questions.

**[Read the final report (PDF)](report/AQI_Pulse_Final_Report.pdf)**

## Run the dashboard

You need Python 3. Do not open `index.html` as a file, use the local server.

**Windows**

```powershell
py server.py
```

**Mac**

```bash
python3 server.py
```

Then open [http://127.0.0.1:8000/](http://127.0.0.1:8000/).

## NASA key (optional)

Without a key, the map shows demo fire points so you can still try the page. Wind and air quality still load live.

For live fire data:

1. Get a key from the [NASA FIRMS API page](https://firms.modaps.eosdis.nasa.gov/api).
2. Create a `.env` file in this folder:

```text
MAP_KEY=your_key_here
```

3. Restart the server.

## Reproduce the report figures

All 8 figures and every number in the report come from one script. It only reads the saved data in `data/`, so no internet or key is needed.

```bash
python3 -m pip install -r python/requirements.txt
python3 python/generate_all_figures.py
```

The figures and `stats.tex` are written to `report/figures/`. To rebuild the PDF (needs LaTeX):

```bash
cd report
pdflatex AQI_Pulse_Final_Report.tex
```

Tests: `python3 python/test_analysis.py` (report code) and `node --test` (dashboard).

## Data

- [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)
- [Open-Meteo Air Quality](https://open-meteo.com/en/docs/air-quality-api)
- [Open-Meteo Weather](https://open-meteo.com/en/docs)
- [OpenFreeMap](https://openfreemap.org/)

## Team

Kriti Subedi (202583086) · Swapnali Subhash Kudale (202583270) · Daniel Dominic (202680822)

We used Claude (Anthropic) for help with plotting.
