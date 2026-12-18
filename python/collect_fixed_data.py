"""Download a fixed, real dataset for the final report.

The report should use the CSV files produced by this script rather than live
API responses. Keeping the collection code in the repository documents how
those fixed inputs were created.

Example:
    MAP_KEY=your_firms_key python3 python/collect_fixed_data.py \
        --start 2026-09-01 --end 2026-10-15

NASA FIRMS limits one area request to at most five days, so longer date ranges
are requested in small chunks and combined.
"""

from __future__ import annotations

import argparse
from csv import DictReader
from datetime import date, timedelta
from io import StringIO
import json
import math
import os
import ssl
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

import pandas as pd

from common import CITY_COORDS, DATA_DIR, haversine_km

try:  # certifi avoids "CERTIFICATE_VERIFY_FAILED" on python.org builds of Python
    import certifi
    SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CONTEXT = ssl.create_default_context()


FIRMS_SOURCES = ("VIIRS_SNPP_NRT", "VIIRS_NOAA20_NRT", "VIIRS_NOAA21_NRT")
FIRMS_MAX_DAYS = 5
SEARCH_RADIUS_KM = 275.0
DEDUPE_KM = 1.5


def fetch_json(base_url: str, params: dict[str, str]) -> dict:
    url = base_url + "?" + urlencode(params)
    request = Request(url, headers={"User-Agent": "AQI-Pulse-COMP6934/1.0"})
    with urlopen(request, timeout=30, context=SSL_CONTEXT) as response:
        return json.loads(response.read().decode("utf-8"))


def collect_open_meteo(start: str, end: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    aqi_rows = []
    weather_rows = []

    for city, (latitude, longitude) in CITY_COORDS.items():
        air = fetch_json(
            "https://air-quality-api.open-meteo.com/v1/air-quality",
            {
                "latitude": str(latitude),
                "longitude": str(longitude),
                "hourly": "us_aqi",
                "start_date": start,
                "end_date": end,
                "timezone": "GMT",
            },
        )
        for timestamp, value in zip(air["hourly"]["time"], air["hourly"]["us_aqi"]):
            if value is not None:
                aqi_rows.append({"city": city, "time_utc": timestamp + "Z", "us_aqi": value})

        weather = fetch_json(
            "https://archive-api.open-meteo.com/v1/archive",
            {
                "latitude": str(latitude),
                "longitude": str(longitude),
                "hourly": "wind_speed_10m,wind_direction_10m",
                "wind_speed_unit": "kmh",
                "start_date": start,
                "end_date": end,
                "timezone": "GMT",
            },
        )
        times = weather["hourly"]["time"]
        speeds = weather["hourly"]["wind_speed_10m"]
        directions_from = weather["hourly"]["wind_direction_10m"]
        for timestamp, speed, direction_from in zip(times, speeds, directions_from):
            if speed is None or direction_from is None:
                continue
            # Open-Meteo reports where the wind comes FROM. The dashboard and
            # report use where the wind moves TOWARD, so rotate by 180 degrees.
            direction_toward = (float(direction_from) + 180.0) % 360.0
            weather_rows.append(
                {
                    "city": city,
                    "time_utc": timestamp + "Z",
                    "wind_speed_kmh": speed,
                    "wind_direction_deg": direction_toward,
                }
            )

    return pd.DataFrame(aqi_rows), pd.DataFrame(weather_rows)


def bounding_box(latitude: float, longitude: float) -> str:
    delta_lat = SEARCH_RADIUS_KM / 111.0
    delta_lon = SEARCH_RADIUS_KM / (111.0 * max(math.cos(math.radians(latitude)), 0.3))
    west = longitude - delta_lon
    south = latitude - delta_lat
    east = longitude + delta_lon
    north = latitude + delta_lat
    return f"{west:.5f},{south:.5f},{east:.5f},{north:.5f}"


def firms_url(map_key: str, source: str, bounds: str, days: int, start: date) -> str:
    return (
        "https://firms.modaps.eosdis.nasa.gov/api/area/csv/"
        f"{quote(map_key, safe='')}/{source}/{quote(bounds, safe=',')}/{days}/{start.isoformat()}"
    )


def fetch_firms_chunk(map_key: str, source: str, bounds: str, days: int, start: date) -> list[dict]:
    request = Request(firms_url(map_key, source, bounds, days, start), headers={"User-Agent": "AQI-Pulse-COMP6934/1.0"})
    with urlopen(request, timeout=30, context=SSL_CONTEXT) as response:
        text = response.read().decode("utf-8-sig")

    if text.startswith("Invalid MAP_KEY"):
        raise RuntimeError("NASA FIRMS rejected MAP_KEY.")

    rows = []
    for row in DictReader(StringIO(text)):
        try:
            latitude = float(row["latitude"])
            longitude = float(row["longitude"])
            day = row["acq_date"]
            time = row["acq_time"].strip().zfill(4)
            timestamp = f"{day}T{time[:2]}:{time[2:]}:00Z"
        except (KeyError, TypeError, ValueError):
            continue
        rows.append({"latitude": latitude, "longitude": longitude, "detected_at_utc": timestamp})
    return rows


def date_chunks(start: date, end: date):
    cursor = start
    while cursor <= end:
        remaining = (end - cursor).days + 1
        days = min(FIRMS_MAX_DAYS, remaining)
        yield cursor, days
        cursor += timedelta(days=days)


def dedupe_fires(rows: list[dict]) -> list[dict]:
    ordered = sorted(rows, key=lambda row: row["detected_at_utc"], reverse=True)
    kept = []
    for row in ordered:
        duplicate = any(
            haversine_km(row["latitude"], row["longitude"], other["latitude"], other["longitude"]) <= DEDUPE_KM
            for other in kept
        )
        if not duplicate:
            kept.append(row)
    return sorted(kept, key=lambda row: row["detected_at_utc"])


def collect_firms(start: date, end: date, map_key: str) -> pd.DataFrame:
    all_rows = []
    for city, (latitude, longitude) in CITY_COORDS.items():
        bounds = bounding_box(latitude, longitude)
        city_rows = []
        for chunk_start, days in date_chunks(start, end):
            for source in FIRMS_SOURCES:
                city_rows.extend(fetch_firms_chunk(map_key, source, bounds, days, chunk_start))
        all_rows.extend(dedupe_fires(city_rows))

    # City search boxes do not overlap for the three study cities, but this
    # second pass protects against accidental duplicates if the study area changes.
    return pd.DataFrame(dedupe_fires(all_rows))


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use YYYY-MM-DD.") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect fixed real data for AQI Pulse.")
    parser.add_argument("--start", required=True, type=parse_date)
    parser.add_argument("--end", required=True, type=parse_date)
    args = parser.parse_args()

    if args.end < args.start:
        parser.error("--end must be on or after --start")

    map_key = os.environ.get("MAP_KEY", "").strip()
    if not map_key:
        parser.error("Set the NASA FIRMS MAP_KEY environment variable before running this script.")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    start_text = args.start.isoformat()
    end_text = args.end.isoformat()

    print(f"Collecting Open-Meteo data for {start_text} to {end_text}...")
    aqi, weather = collect_open_meteo(start_text, end_text)
    print("Collecting NASA FIRMS detections...")
    fires = collect_firms(args.start, args.end, map_key)

    aqi.to_csv(DATA_DIR / "aqi_hourly.csv", index=False)
    weather.to_csv(DATA_DIR / "weather_hourly.csv", index=False)
    fires.to_csv(DATA_DIR / "fire_detections.csv", index=False)

    print(f"Saved {len(aqi):,} AQI rows, {len(weather):,} weather rows, and {len(fires):,} fire detections.")
    print("Run: python3 python/check_data.py")
    print("Then: python3 python/generate_all_figures.py")


if __name__ == "__main__":
    main()
