# AQI Pulse

<<<<<<< HEAD
Wildfires, wind, and air quality for Los Angeles, Denver, and Seattle.

## Run

You need Python 3. Do not open `index.html` as a file — use the local server.

**Windows**

```powershell
py server.py
=======
**Wildfire smoke, wind and air quality in one view.**
COMP 6934 – Introduction to Data Visualization, Memorial University of Newfoundland (Fall 2026)

![AQI Pulse dashboard](docs/images/dashboard.png)

Most air-quality apps only show one number. We wanted to add the context behind it: is the air getting better or worse, are there fires nearby, and is the wind blowing their smoke toward the city? The project has two parts:

- **An interactive dashboard** that shows what is happening right now in Los Angeles, Denver or Seattle.
- **A final report** where we use a saved snapshot of real data and eight Python figures to check what the dashboard can and can't tell people.

**[Read the final report (PDF)](report/AQI_Pulse_Final_Report.pdf)**

## What we found

| Question | Answer |
| --- | --- |
| Are nearby fires and wind linked to short-term air quality? | Only locally. In Seattle the AQI was about 6.6 points higher on days with upwind fires (p = 0.04). Los Angeles and Denver showed no link, and only 20% of nearby fires were upwind. |
| Can the AQI be labelled Worsening / Stable / Improving? | Yes, as a description of the last hour. With a 1-hour, 5-point rule, Worsening and Improving labels held up 90–100% of the time. With 3- or 6-hour rules, Worsening held only 51–57% of the time. |
| How much does satellite timing matter? | A lot. Fires are only seen in two short windows a day, and in Seattle the air got worse about a day before the fires showed up in the data. |

## Quick start

You need **Python 3.9 or newer**. On Windows, type `py` instead of `python3`.

```bash
git clone https://github.com/swapnalik-commits/aqi-pulse.git
cd aqi-pulse
python3 -m pip install -r python/requirements.txt
>>>>>>> 25ec2dee8d5af046d5bdc03ac05090cbe85d71b6
```

**Run the dashboard**

```bash
python3 server.py
```

Then open <http://127.0.0.1:8000/> (don't open `index.html` directly as a file). Stop the server with `Ctrl+C`.

<<<<<<< HEAD
## NASA key (optional)

Without a key, the map shows demo fire points so you can still try the page. Wind and air quality still load live.

For live fire data:

1. Get a key from the [NASA FIRMS API page](https://firms.modaps.eosdis.nasa.gov/api).
2. Create a `.env` file in this folder:

```text
MAP_KEY=your_key_here
=======
**Reproduce every figure and number in the report**

```bash
python3 python/generate_all_figures.py
>>>>>>> 25ec2dee8d5af046d5bdc03ac05090cbe85d71b6
```

This reads the saved data in `data/` (no internet needed) and writes the 8 figures and `stats.tex` to `report/figures/`.

**Rebuild the report PDF** (optional, needs LaTeX)

```bash
cd report
latexmk -pdf AQI_Pulse_Final_Report.tex
```

### Live fire data (optional)

Without a NASA key the map shows clearly labelled **DEMO SAMPLE** fires, so the page still works. Air quality, wind and map tiles always load live. To see real fires:

1. Get a free key from the [NASA FIRMS API page](https://firms.modaps.eosdis.nasa.gov/api).
2. Create a file called `.env` in the project folder containing `MAP_KEY=your_key_here`.
3. Restart the server.

<<<<<<< HEAD
## Data

- [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)
- [Open-Meteo Air Quality](https://open-meteo.com/en/docs/air-quality-api)
- [Open-Meteo Weather](https://open-meteo.com/en/docs)
- [OpenFreeMap](https://openfreemap.org/)
=======
The key stays on the server and never reaches the browser. `.env` is ignored by Git.

## The dashboard

| Part | What it shows |
| --- | --- |
| **Sky band** | Current US AQI, a health note, and the 1-hour trend with the actual change (e.g. “+8 AQI in the last 1 hour”). |
| **Fires and wind map** | NASA fire detections from the last 5 days within 275 km. Darker dots are upwind, larger dots are newer, and the shaded area is the upwind side, where smoke could come from. |
| **Multi-city line chart** | US AQI for all three cities on one time axis (24 hours, month or year). |
| **Heatmap** | AQI by city and time on a fixed 0–200 colour scale, with a legend. |
| **Wind rose** | Which way the wind blew and how fast, for the selected city. |
| **Violin plot** | How AQI values are spread in each city. Cities can be toggled. |
| **What changed** | A three-line plain-language summary of fires, wind and air quality. |

Hover any chart for exact values. Clicking a city in the line chart, heatmap or violin plot selects it everywhere.

![Heatmap, wind rose, AQI distribution and the What changed summary](docs/images/dashboard-panels.png)

## The report

The report answers the three research questions with eight figures, each a different plot type and each made by `python/generate_all_figures.py` from the fixed data (1 September – 15 October 2026).

| Fig. | Plot type | Question |
| --- | --- | --- |
| 1 | Map of fire detections (upwind vs other) | RQ1 |
| 2 | Wind rose | RQ1 |
| 3 | Line chart of daily AQI (small multiples) | RQ1 |
| 4 | Scatter plot: upwind fires vs AQI anomaly | RQ1 |
| 5 | Violin plot of hourly AQI | RQ2 |
| 6 | Grouped bar chart: trend-rule backtest | RQ2 |
| 7 | Histogram of detection hour | RQ3 |
| 8 | Heatmap of lagged correlation | RQ3 |

<p>
  <img src="report/figures/fig1_fire_map.png" alt="Figure 1: fire detections around each city" width="100%">
</p>
<p>
  <img src="report/figures/fig7_detection_hours.png" alt="Figure 7: detection times by hour" width="49%">
  <img src="report/figures/fig8_lag_heatmap.png" alt="Figure 8: lagged correlation heatmap" width="49%">
</p>

## Data

| Source | Used for |
| --- | --- |
| [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) (VIIRS near-real-time, 3 satellites) | Fire detections |
| [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) | Hourly US AQI |
| [Open-Meteo Weather API](https://open-meteo.com/en/docs) | Wind speed and direction |
| [OpenFreeMap](https://openfreemap.org/) | Map tiles (dashboard) |
| COMP 6934 course materials (`countries.shp`) | Coastlines in Figure 1 |

The fixed report data in `data/` were downloaded with `python/collect_fixed_data.py`.

## Project structure

```text
aqi-pulse/
├── index.html, css/, js/      Interactive dashboard
├── server.py                  Local server (keeps the NASA key private)
├── python/                    Report code: data download, checks, figures, tests
├── data/                      Fixed dataset used by the report
├── report/                    LaTeX report, PDF and generated figures
├── tests/                     Dashboard tests
└── docs/                      Project proposal, design notes and working notes
```

## Tests

```bash
python3 python/test_analysis.py    # report analysis (10 tests)
node --test                        # dashboard logic (20 tests, needs Node.js 18+)
```

## Team
>>>>>>> 25ec2dee8d5af046d5bdc03ac05090cbe85d71b6

Kriti Subedi (202583086) · Swapnali Subhash Kudale (202583270) · Daniel Dominic (202680822)

We used Claude (Anthropic) for help with plotting.

## License

[MIT](LICENSE)
