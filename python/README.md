# Python report figures

The final COMP 6934 report figures are generated from the fixed CSV files in `data/`.
The dashboard can remain interactive, but the report does **not** depend on live API calls.
That makes the submitted figures reproducible even if an external service changes later.

## Setup

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r python/requirements.txt
```


## Build the fixed dataset

You only need this to download the data again. The saved CSV files in `data/` are already the report's dataset (1 September to 15 October 2026), so `generate_all_figures.py` works without it. To rebuild that same window you need a real NASA FIRMS MAP_KEY:

```bash
MAP_KEY=your_key python3 python/collect_fixed_data.py --start 2026-09-01 --end 2026-10-15
```

The script downloads real Open-Meteo AQI/weather data, converts meteorological wind direction from **from-direction** to the dashboard's **toward-direction**, queries FIRMS in five-day chunks, de-duplicates nearby satellite detections, and writes the three fixed CSV files in `data/`. Never commit a MAP_KEY to Git.

## Check the fixed data

```bash
python3 python/check_data.py
```

## Generate every report figure

```bash
python3 python/generate_all_figures.py
```

Outputs are written to `report/figures/`:

| File | Plot type | Used for |
| --- | --- | --- |
| `fig1_fire_map` | Map of FIRMS detections, upwind at detection time vs other | RQ1 |
| `fig2_wind_rose` | Wind rose (polar stacked bar) | RQ1 |
| `fig3_daily_aqi` | Line chart, daily AQI with upwind-fire days marked | RQ1 |
| `fig4_fire_vs_aqi` | Scatter plot with Spearman ρ and permutation test | RQ1 |
| `fig5_aqi_distribution` | Violin plot of hourly AQI | RQ2 |
| `fig6_trend_rules` | Grouped bar chart, backtest of three trend rules | RQ2 |
| `fig7_detection_hours` | Histogram of detection hour (UTC) | RQ3 |
| `fig8_lag_heatmap` | Heatmap of lagged correlation | RQ3 |

Each figure is saved as PDF (used by LaTeX) and PNG (preview). The script also writes:

- `stats.tex`: every number quoted in the report, as LaTeX macros (`\stat{rhoSea}` etc.), so the text always matches the data
- `trend_rule_backtest.csv` and `daily_city_summary.csv`: the tables behind Figures 4, 6 and 8

The background map in Figure 1 uses `data/countries.shp` (world map from the COMP 6934 course materials), read with a small built-in reader, so no extra map library is needed.

## Tests

```bash
python3 python/test_analysis.py
```

The unit tests check the geometry helpers, the trend rule (same as `js/trend.js`) and the map reader. They are not used as report evidence.

## Code style

The scripts intentionally use straightforward functions and explicit column checks. The analysis should be easy for another student or the instructor to read, run, and explain without hidden state or notebook-only steps.
