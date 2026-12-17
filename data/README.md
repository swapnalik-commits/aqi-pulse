# Fixed analysis data

The final report should use a **fixed snapshot of real data**, not the dashboard's demo fire points and not changing live API results.

The three CSV files here cover **1 September – 15 October 2026** and were downloaded with `python/collect_fixed_data.py`.

## `aqi_hourly.csv`

Required columns:

```text
city,time_utc,us_aqi
```

Example format (illustrative schema only):

```text
Los Angeles,2026-10-01T00:00:00Z,61
```

## `weather_hourly.csv`

Required columns:

```text
city,time_utc,wind_speed_kmh,wind_direction_deg
```

`wind_direction_deg` must use the same **toward-direction** convention used by the dashboard analysis. Keep this convention documented when exporting the data.

## `fire_detections.csv`

Required columns:

```text
latitude,longitude,detected_at_utc
```

These rows must be **real NASA FIRMS detections**. Do not copy the labeled demo locations from `server.py` into this file.

## `countries.shp`

World country outlines from the COMP 6934 course materials (Lecture 22). Used only as the background of Figure 1.

## Reproducibility rule

Once the report analysis is finalized, do not silently replace these CSVs with newer observations. If the study window changes, update the report text, regenerate all figures, and commit the new data and figures together.
