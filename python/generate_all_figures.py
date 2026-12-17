"""Generate every figure used by the AQI Pulse final report.

Run from the project root with:

    python3 python/generate_all_figures.py

The script reads fixed CSV files from data/ and writes publication-ready PDF
and PNG figures to report/figures/. It never uses demo fire locations.
"""

from __future__ import annotations

import argparse
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import (
    CITY_COORDS,
    CITY_ORDER,
    SEARCH_RADIUS_KM,
    fire_is_upwind,
    haversine_km,
    read_csv,
    require_columns,
    save_figure,
)


AQI_COLUMNS = {"city", "time_utc", "us_aqi"}
WEATHER_COLUMNS = {"city", "time_utc", "wind_speed_kmh", "wind_direction_deg"}
FIRE_COLUMNS = {"latitude", "longitude", "detected_at_utc"}


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    aqi = read_csv("aqi_hourly.csv", ("time_utc",))
    weather = read_csv("weather_hourly.csv", ("time_utc",))
    fires = read_csv("fire_detections.csv", ("detected_at_utc",))

    require_columns(aqi, AQI_COLUMNS, "data/aqi_hourly.csv")
    require_columns(weather, WEATHER_COLUMNS, "data/weather_hourly.csv")
    require_columns(fires, FIRE_COLUMNS, "data/fire_detections.csv")

    aqi = aqi.dropna(subset=["city", "time_utc", "us_aqi"]).copy()
    weather = weather.dropna(subset=["city", "time_utc", "wind_speed_kmh", "wind_direction_deg"]).copy()
    fires = fires.dropna(subset=["latitude", "longitude", "detected_at_utc"]).copy()

    aqi = aqi[aqi["city"].isin(CITY_ORDER)].sort_values(["city", "time_utc"])
    weather = weather[weather["city"].isin(CITY_ORDER)].sort_values(["city", "time_utc"])

    if aqi.empty:
        raise ValueError("AQI data contains no rows for Los Angeles, Denver, or Seattle.")
    if weather.empty:
        raise ValueError("Weather data contains no rows for Los Angeles, Denver, or Seattle.")
    if fires.empty:
        raise ValueError("Fire data is empty. Report figures must use real FIRMS detections, not demo points.")

    return aqi, weather, fires


def choose_window(frame: pd.DataFrame, days: int) -> pd.DataFrame:
    """Use the most recent complete window available in the fixed dataset."""
    end = frame["time_utc"].max()
    start = end - pd.Timedelta(days=days)
    return frame[frame["time_utc"].between(start, end)].copy()


def plot_aqi_timeseries(aqi: pd.DataFrame, days: int = 7) -> None:
    data = choose_window(aqi, days)
    fig, ax = plt.subplots(figsize=(9.0, 4.7))

    for city in CITY_ORDER:
        city_data = data[data["city"] == city]
        if city_data.empty:
            continue
        ax.plot(city_data["time_utc"], city_data["us_aqi"], linewidth=1.8, label=city)

    ax.set_title(f"Hourly US AQI across cities — latest {days} days in the dataset")
    ax.set_xlabel("Date")
    ax.set_ylabel("US AQI")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, ncol=3)
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=5, maxticks=9))
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(ax.xaxis.get_major_locator()))
    fig.tight_layout()
    save_figure(fig, "fig2_aqi_timeseries")
    plt.close(fig)


def plot_aqi_heatmap(aqi: pd.DataFrame, days: int = 31) -> None:
    data = choose_window(aqi, days)
    data["date"] = data["time_utc"].dt.floor("D")
    daily = data.groupby(["city", "date"], as_index=False)["us_aqi"].mean()
    matrix = daily.pivot(index="city", columns="date", values="us_aqi").reindex(CITY_ORDER)

    fig, ax = plt.subplots(figsize=(9.0, 3.5))
    image = ax.imshow(matrix.to_numpy(), aspect="auto", interpolation="nearest")
    ax.set_title(f"Mean daily US AQI — latest {days} days in the dataset")
    ax.set_yticks(range(len(matrix.index)), matrix.index)

    columns = list(matrix.columns)
    if columns:
        step = max(1, len(columns) // 8)
        ticks = list(range(0, len(columns), step))
        ax.set_xticks(ticks, [columns[i].strftime("%b %d") for i in ticks], rotation=45, ha="right")
    ax.set_xlabel("Date")
    ax.set_ylabel("City")
    colorbar = fig.colorbar(image, ax=ax, pad=0.02)
    colorbar.set_label("Mean US AQI")
    fig.tight_layout()
    save_figure(fig, "fig3_aqi_heatmap")
    plt.close(fig)


def plot_aqi_violin(aqi: pd.DataFrame, days: int = 31) -> None:
    data = choose_window(aqi, days)
    groups = []
    labels = []
    for city in CITY_ORDER:
        values = data.loc[data["city"] == city, "us_aqi"].dropna().to_numpy()
        if len(values):
            groups.append(values)
            labels.append(city)

    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    violin = ax.violinplot(groups, showmeans=False, showmedians=True, showextrema=False)
    for body in violin["bodies"]:
        body.set_alpha(0.55)

    for position, values in enumerate(groups, start=1):
        q1, median, q3 = np.percentile(values, [25, 50, 75])
        ax.vlines(position, q1, q3, linewidth=5)
        ax.scatter(position, median, s=22, zorder=3)

    ax.set_title(f"Distribution of hourly US AQI — latest {days} days")
    ax.set_ylabel("US AQI")
    ax.set_xticks(range(1, len(labels) + 1), labels)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    save_figure(fig, "fig4_aqi_distribution")
    plt.close(fig)


def direction_label(center_deg: float) -> str:
    labels = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return labels[int(((center_deg + 22.5) % 360) // 45)]


def plot_wind_rose(weather: pd.DataFrame, city: str = "Los Angeles", days: int = 31) -> None:
    city_data = choose_window(weather[weather["city"] == city], days)
    directions = city_data["wind_direction_deg"].to_numpy() % 360
    speeds = city_data["wind_speed_kmh"].to_numpy()

    direction_edges = np.arange(-22.5, 360 + 22.5, 45)
    speed_edges = np.array([0, 5, 10, 20, np.inf])
    direction_centers = np.arange(0, 360, 45)

    counts = np.zeros((len(direction_centers), len(speed_edges) - 1), dtype=int)
    wrapped = ((directions + 22.5) % 360) - 22.5
    for i in range(len(direction_centers)):
        in_direction = (wrapped >= direction_edges[i]) & (wrapped < direction_edges[i + 1])
        for j in range(len(speed_edges) - 1):
            in_speed = (speeds >= speed_edges[j]) & (speeds < speed_edges[j + 1])
            counts[i, j] = np.count_nonzero(in_direction & in_speed)

    theta = np.deg2rad(direction_centers)
    width = np.deg2rad(38)
    fig, ax = plt.subplots(figsize=(6.7, 6.1), subplot_kw={"projection": "polar"})
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)

    bottom = np.zeros(len(direction_centers))
    labels = ["0–5", "5–10", "10–20", "20+"]
    for j, label in enumerate(labels):
        values = counts[:, j]
        ax.bar(theta, values, width=width, bottom=bottom, alpha=0.72, label=f"{label} km/h")
        bottom += values

    ax.set_xticks(theta, [direction_label(value) for value in direction_centers])
    ax.set_title(f"Wind direction and speed in {city}\nlatest {days} days", pad=18)
    ax.legend(title="Wind speed", loc="lower left", bbox_to_anchor=(1.02, 0.05), frameon=False)
    fig.tight_layout()
    save_figure(fig, "fig5_wind_rose")
    plt.close(fig)


def latest_weather_for_city(weather: pd.DataFrame, city: str) -> pd.Series:
    city_data = weather[weather["city"] == city]
    if city_data.empty:
        raise ValueError(f"No weather rows found for {city}.")
    return city_data.iloc[-1]


def plot_fire_map(fires: pd.DataFrame, weather: pd.DataFrame, city: str = "Los Angeles") -> None:
    city_lat, city_lon = CITY_COORDS[city]
    wind = latest_weather_for_city(weather, city)
    wind_toward = float(wind["wind_direction_deg"])

    selected = fires.copy()
    selected["distance_km"] = selected.apply(
        lambda row: haversine_km(city_lat, city_lon, float(row["latitude"]), float(row["longitude"])), axis=1
    )
    selected = selected[selected["distance_km"] <= SEARCH_RADIUS_KM].copy()
    selected["upwind"] = selected.apply(
        lambda row: fire_is_upwind(
            float(row["latitude"]), float(row["longitude"]), city_lat, city_lon, wind_toward
        ),
        axis=1,
    )

    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    other = selected[~selected["upwind"]]
    upwind = selected[selected["upwind"]]

    ax.scatter(other["longitude"], other["latitude"], s=22, alpha=0.45, label="Nearby FIRMS detection")
    ax.scatter(upwind["longitude"], upwind["latitude"], s=50, marker="^", label="Approximately upwind")
    ax.scatter([city_lon], [city_lat], s=90, marker="*", label=city, zorder=5)

    arrow_length = 1.0
    angle = np.deg2rad(90 - wind_toward)
    ax.arrow(
        city_lon,
        city_lat,
        arrow_length * np.cos(angle),
        arrow_length * np.sin(angle),
        width=0.018,
        head_width=0.16,
        length_includes_head=True,
    )

    ax.set_title(f"Recent FIRMS detections around {city} with wind-toward direction")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.grid(alpha=0.2)
    ax.legend(frameon=False, loc="best")
    ax.set_aspect("equal", adjustable="datalim")
    fig.tight_layout()
    save_figure(fig, "fig1_fire_map")
    plt.close(fig)


def build_fire_exposure(
    aqi: pd.DataFrame,
    weather: pd.DataFrame,
    fires: pd.DataFrame,
    city: str,
    fire_lookback_hours: int = 24,
) -> pd.DataFrame:
    """Create hourly AQI-change and recent-upwind-fire observations for one city."""
    city_lat, city_lon = CITY_COORDS[city]
    air = aqi[aqi["city"] == city][["time_utc", "us_aqi"]].copy()
    wind = weather[weather["city"] == city][["time_utc", "wind_direction_deg"]].copy()
    merged = pd.merge_asof(
        air.sort_values("time_utc"),
        wind.sort_values("time_utc"),
        on="time_utc",
        direction="nearest",
        tolerance=pd.Timedelta("1h"),
    )
    merged["aqi_change_1h"] = merged["us_aqi"].diff()

    nearby = fires.copy()
    nearby["distance_km"] = nearby.apply(
        lambda row: haversine_km(city_lat, city_lon, float(row["latitude"]), float(row["longitude"])), axis=1
    )
    nearby = nearby[nearby["distance_km"] <= SEARCH_RADIUS_KM].copy()

    exposure = []
    for row in merged.itertuples(index=False):
        if pd.isna(row.wind_direction_deg):
            exposure.append(np.nan)
            continue
        start = row.time_utc - pd.Timedelta(hours=fire_lookback_hours)
        recent = nearby[nearby["detected_at_utc"].between(start, row.time_utc)]
        count = 0
        for fire in recent.itertuples(index=False):
            if fire_is_upwind(
                float(fire.latitude),
                float(fire.longitude),
                city_lat,
                city_lon,
                float(row.wind_direction_deg),
            ):
                count += 1
        exposure.append(count)

    merged["upwind_fires_24h"] = exposure
    return merged.dropna(subset=["aqi_change_1h", "upwind_fires_24h"])


def plot_fire_aqi_relationship(aqi: pd.DataFrame, weather: pd.DataFrame, fires: pd.DataFrame) -> None:
    frames = []
    for city in CITY_ORDER:
        city_frame = build_fire_exposure(aqi, weather, fires, city)
        city_frame["city"] = city
        frames.append(city_frame)
    data = pd.concat(frames, ignore_index=True)

    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for city in CITY_ORDER:
        city_data = data[data["city"] == city]
        ax.scatter(
            city_data["upwind_fires_24h"],
            city_data["aqi_change_1h"],
            s=20,
            alpha=0.45,
            label=city,
        )

    ax.axhline(0, linewidth=1)
    ax.set_title("Recent upwind FIRMS detections vs. 1-hour AQI change")
    ax.set_xlabel("Upwind FIRMS detections in previous 24 hours")
    ax.set_ylabel("1-hour change in US AQI")
    ax.grid(alpha=0.2)
    ax.legend(frameon=False)
    fig.tight_layout()
    save_figure(fig, "fig6_fire_aqi_relationship")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate all AQI Pulse report figures from fixed CSV data.")
    parser.add_argument("--map-city", choices=CITY_ORDER, default="Los Angeles")
    parser.add_argument("--wind-city", choices=CITY_ORDER, default="Los Angeles")
    args = parser.parse_args()

    aqi, weather, fires = load_inputs()
    plot_fire_map(fires, weather, args.map_city)
    plot_aqi_timeseries(aqi)
    plot_aqi_heatmap(aqi)
    plot_aqi_violin(aqi)
    plot_wind_rose(weather, args.wind_city)
    plot_fire_aqi_relationship(aqi, weather, fires)

    print("Generated 6 report figures in report/figures/.")


if __name__ == "__main__":
    main()
