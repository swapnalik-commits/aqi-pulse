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

Use a real NASA FIRMS MAP_KEY and choose the exact study window you will describe in the report:

```bash
MAP_KEY=your_key python3 python/collect_fixed_data.py --start 2026-12-10 --end 2026-12-14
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

Optional map / wind city:

```bash
python3 python/generate_all_figures.py --map-city Seattle --wind-city Seattle
```

Outputs are written to `report/figures/` as both PDF and PNG files:

- `fig1_fire_map`
- `fig2_aqi_timeseries`
- `fig3_aqi_heatmap`
- `fig4_aqi_distribution`
- `fig5_wind_rose`
- `fig6_fire_aqi_relationship`

## Tests

```bash
python3 python/test_analysis.py
```

The unit tests use tiny synthetic coordinates only to verify geometry helpers. They are not used as report evidence.

## Code style

The scripts intentionally use straightforward functions and explicit column checks. The analysis should be easy for another student or the instructor to read, run, and explain without hidden state or notebook-only steps.
