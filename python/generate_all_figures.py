"""Generate every figure and every number used in the AQI Pulse final report.

Run from the project root:

    python3 python/generate_all_figures.py

Inputs  : the fixed CSV snapshot in data/ (no live API calls, no demo fires).
Outputs : report/figures/fig1 ... fig8 (PDF for LaTeX, PNG for previews)
          report/figures/stats.tex  (numbers quoted in the report text)

Research questions (from the project proposal):
  RQ1  Is there a relationship between nearby fire activity, wind direction
       and short-term changes in air quality?
  RQ2  Can the AQI be reliably labelled Worsening / Stable / Improving?
  RQ3  How does the timing of satellite fire data affect a real-time estimate?
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # draw to files only, so the script also runs without a display

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd

from common import (
    CITY_COLOURS,
    CITY_COORDS,
    CITY_ORDER,
    DATA_DIR,
    FIGURE_DIR,
    OTHER_COLOUR,
    SEARCH_RADIUS_KM,
    UPWIND_COLOUR,
    apply_style,
    fire_is_upwind,
    haversine_km,
    read_csv,
    read_polygon_shapefile,
    require_columns,
    save_figure,
    trend_labels,
)

AQI_COLUMNS = {"city", "time_utc", "us_aqi"}
WEATHER_COLUMNS = {"city", "time_utc", "wind_speed_kmh", "wind_direction_deg"}
FIRE_COLUMNS = {"latitude", "longitude", "detected_at_utc"}

TREND_RULES = [(1, 5), (3, 10), (6, 10)]  # (hours back, AQI threshold); (1, 5) is the dashboard rule
LAGS = range(-3, 4)                        # days between fire day and AQI day for the lag heatmap
RANDOM_SEED = 6934                         # fixed seed so the permutation test always gives the same p-value
PERMUTATIONS = 10_000

STATS: dict[str, str] = {}  # every number quoted in the report, written to stats.tex


def stat(name: str, value, fmt: str = "{}") -> None:
    STATS[name] = fmt.format(value)


# =================================================================== loading
def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Read and validate the three fixed CSV files."""
    aqi = read_csv("aqi_hourly.csv", ("time_utc",))
    weather = read_csv("weather_hourly.csv", ("time_utc",))
    fires = read_csv("fire_detections.csv", ("detected_at_utc",))

    require_columns(aqi, AQI_COLUMNS, "data/aqi_hourly.csv")
    require_columns(weather, WEATHER_COLUMNS, "data/weather_hourly.csv")
    require_columns(fires, FIRE_COLUMNS, "data/fire_detections.csv")

    aqi = aqi.dropna(subset=list(AQI_COLUMNS))
    weather = weather.dropna(subset=list(WEATHER_COLUMNS))
    fires = fires.dropna(subset=list(FIRE_COLUMNS))

    aqi = aqi[aqi["city"].isin(CITY_ORDER)].sort_values(["city", "time_utc"]).reset_index(drop=True)
    weather = weather[weather["city"].isin(CITY_ORDER)].sort_values(["city", "time_utc"]).reset_index(drop=True)

    if aqi.empty or weather.empty:
        raise ValueError("AQI or weather data has no rows for Los Angeles, Denver, or Seattle.")
    if fires.empty:
        raise ValueError("Fire data is empty. Report figures must use real FIRMS detections, not demo points.")
    return aqi, weather, fires


def fires_near_cities(fires: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    """One row per (city, fire within 275 km), with the wind at the detection hour.

    A fire counts as upwind when, at the hour it was detected, the wind was
    blowing from the fire toward the city (within 45 degrees).
    """
    frames = []
    for city, (lat, lon) in CITY_COORDS.items():
        distance = fires.apply(lambda r: haversine_km(lat, lon, r["latitude"], r["longitude"]), axis=1)
        near = fires[distance <= SEARCH_RADIUS_KM].copy()
        near["city"] = city
        near["distance_km"] = distance[distance <= SEARCH_RADIUS_KM]
        frames.append(near)
    near = pd.concat(frames, ignore_index=True)

    near["hour"] = near["detected_at_utc"].dt.round("h")
    wind = weather.rename(columns={"time_utc": "hour"})[["city", "hour", "wind_speed_kmh", "wind_direction_deg"]]
    near = near.merge(wind, on=["city", "hour"], how="left")
    near["upwind"] = [
        False if pd.isna(r.wind_direction_deg)
        else fire_is_upwind(r.latitude, r.longitude, *CITY_COORDS[r.city], r.wind_direction_deg)
        for r in near.itertuples(index=False)
    ]
    near["date"] = near["detected_at_utc"].dt.floor("D")
    return near


def daily_table(aqi: pd.DataFrame, near: pd.DataFrame) -> pd.DataFrame:
    """Daily mean / min / max AQI per city with the number of (upwind) detections that day."""
    hourly = aqi.assign(date=aqi["time_utc"].dt.floor("D"))
    daily = hourly.groupby(["city", "date"])["us_aqi"].agg(mean="mean", low="min", high="max").reset_index()
    upwind = near[near["upwind"]].groupby(["city", "date"]).size().rename("upwind_fires")
    every = near.groupby(["city", "date"]).size().rename("all_fires")
    daily = daily.join(upwind, on=["city", "date"]).join(every, on=["city", "date"])
    daily[["upwind_fires", "all_fires"]] = daily[["upwind_fires", "all_fires"]].fillna(0).astype(int)
    daily["anomaly"] = daily["mean"] - daily.groupby("city")["mean"].transform("median")
    return daily.sort_values(["city", "date"]).reset_index(drop=True)


def permutation_p_value(values: np.ndarray, flags: np.ndarray, rng: np.random.Generator) -> float:
    """Two-sided permutation test for a difference in means between flagged and other days."""
    observed = values[flags].mean() - values[~flags].mean()
    hits = 0
    for _ in range(PERMUTATIONS):
        shuffled = rng.permutation(flags)
        if abs(values[shuffled].mean() - values[~shuffled].mean()) >= abs(observed):
            hits += 1
    return (hits + 1) / (PERMUTATIONS + 1)


def spearman(a, b) -> float:
    """Spearman rank correlation using only pandas (no SciPy needed).

    Rows where either value is missing are dropped first, then both columns are
    ranked and the ordinary (Pearson) correlation of the ranks is returned.
    """
    pair = pd.concat([pd.Series(a).reset_index(drop=True), pd.Series(b).reset_index(drop=True)], axis=1).dropna()
    return pair.iloc[:, 0].rank().corr(pair.iloc[:, 1].rank())


def city_key(city: str) -> str:
    return {"Los Angeles": "LA", "Denver": "Den", "Seattle": "Sea"}[city]


# ============================================================ RQ1 figures
def plot_fire_map(near: pd.DataFrame) -> None:
    """Fig 1 (map): where the detections were, and which were upwind when detected."""
    land = read_polygon_shapefile(DATA_DIR / "countries.shp")
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.95))

    for ax, city in zip(axes, CITY_ORDER):
        lat, lon = CITY_COORDS[city]
        half_lat = 3.0
        half_lon = half_lat / np.cos(np.radians(lat))
        ax.set_facecolor("#EAF2F8")
        for ring in land:
            if ring[:, 0].max() < lon - 8 or ring[:, 0].min() > lon + 8:
                continue
            ax.fill(ring[:, 0], ring[:, 1], color="#F7F7F4", edgecolor="#B5B5B5", linewidth=0.5, zorder=1)

        # 275 km search circle
        angles = np.linspace(0, 2 * np.pi, 200)
        r_lat = SEARCH_RADIUS_KM / 111.0
        ax.plot(lon + r_lat / np.cos(np.radians(lat)) * np.sin(angles), lat + r_lat * np.cos(angles),
                ls="--", lw=0.8, color="#555555", zorder=2)

        rows = near[near["city"] == city]
        other, up = rows[~rows["upwind"]], rows[rows["upwind"]]
        ax.scatter(other["longitude"], other["latitude"], s=9, color=OTHER_COLOUR, alpha=0.55, lw=0, zorder=3)
        ax.scatter(up["longitude"], up["latitude"], s=20, marker="^", color=UPWIND_COLOUR,
                   edgecolor="white", linewidth=0.3, zorder=4)
        ax.scatter([lon], [lat], s=110, marker="*", color="black", edgecolor="white", linewidth=0.6, zorder=5)

        ax.set_xlim(lon - half_lon, lon + half_lon)
        ax.set_ylim(lat - half_lat, lat + half_lat)
        ax.set_aspect(1 / np.cos(np.radians(lat)))
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(True)
            spine.set_color("#999999")
        share = 100 * len(up) / max(len(rows), 1)
        ax.set_title(city, color=CITY_COLOURS[city])
        ax.text(0.5, -0.06, f"{len(rows)} detections, {len(up)} upwind ({share:.0f}%)",
                transform=ax.transAxes, ha="center", va="top", fontsize=8)

    handles = [
        Line2D([], [], marker="*", ls="", color="black", markersize=10, label="City"),
        Line2D([], [], marker="^", ls="", color=UPWIND_COLOUR, markersize=6, label="Upwind when detected"),
        Line2D([], [], marker="o", ls="", color=OTHER_COLOUR, markersize=4, label="Other detection"),
        Line2D([], [], ls="--", color="#555555", label="275 km search radius"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.07))
    fig.tight_layout(w_pad=0.6)
    save_figure(fig, "fig1_fire_map")
    plt.close(fig)


def plot_wind_rose(weather: pd.DataFrame) -> None:
    """Fig 2 (polar bar / wind rose): which way the wind usually blew in each city."""
    sectors = np.arange(0, 360, 45)
    labels = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    speed_bins = [(0, 5, "0–5"), (5, 10, "5–10"), (10, 20, "10–20"), (20, np.inf, "20+")]
    colours = ["#C6DBEF", "#6BAED6", "#2171B5", "#08306B"]

    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.75), subplot_kw={"projection": "polar"})
    # One shared radial scale, so equal petal lengths mean equal shares in every city.
    shared_max = 0.0
    for city in CITY_ORDER:
        direction = weather.loc[weather["city"] == city, "wind_direction_deg"].to_numpy() % 360
        sector = (((direction + 22.5) % 360) // 45).astype(int)
        shared_max = max(shared_max, np.bincount(sector, minlength=8).max() / len(sector) * 100)
    shared_max = np.ceil(shared_max / 10) * 10
    for ax, city in zip(axes, CITY_ORDER):
        rows = weather[weather["city"] == city]
        direction = rows["wind_direction_deg"].to_numpy() % 360
        sector = (((direction + 22.5) % 360) // 45).astype(int)
        speed = rows["wind_speed_kmh"].to_numpy()
        bottom = np.zeros(len(sectors))
        for (low, high, label), colour in zip(speed_bins, colours):
            share = np.array([np.mean((sector == i) & (speed >= low) & (speed < high)) * 100 for i in range(8)])
            ax.bar(np.radians(sectors), share, width=np.radians(40), bottom=bottom, color=colour,
                   edgecolor="white", linewidth=0.4, label=f"{label} km/h")
            bottom += share
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(-1)
        ax.set_xticks(np.radians(sectors), labels, fontsize=7.5)
        ticks = list(range(10, int(shared_max) + 1, 10))
        ax.set_yticks(ticks)
        ax.set_yticklabels([f"{v}%" for v in ticks], fontsize=6.5, color="#666666")
        ax.set_ylim(0, shared_max)
        ax.set_rlabel_position(157.5)
        ax.set_title(city, color=CITY_COLOURS[city], pad=12)

        top = labels[int(np.argmax(bottom))]
        stat(f"wind{city_key(city)}Top", top)
        stat(f"wind{city_key(city)}TopPct", bottom.max(), "{:.0f}")
        stat(f"wind{city_key(city)}MeanSpeed", speed.mean(), "{:.1f}")

    handles, legend_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, legend_labels, title="Bars point where the wind blows toward; length = share of all hours; colour = wind speed", loc="lower center",
               ncol=4, bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout()
    save_figure(fig, "fig2_wind_rose")
    plt.close(fig)


def plot_daily_aqi(daily: pd.DataFrame) -> None:
    """Fig 3 (line chart, small multiples): daily AQI over time with upwind-fire days marked."""
    fig, axes = plt.subplots(3, 1, figsize=(7.2, 3.9), sharex=True)
    for ax, city in zip(axes, CITY_ORDER):
        rows = daily[daily["city"] == city]
        colour = CITY_COLOURS[city]
        ax.axhspan(0, 50, color="#00E400", alpha=0.08, lw=0)
        ax.axhspan(50, 100, color="#FFFF00", alpha=0.10, lw=0)
        ax.fill_between(rows["date"], rows["low"], rows["high"], color=colour, alpha=0.18, lw=0)
        ax.plot(rows["date"], rows["mean"], color=colour, lw=1.6)
        fire_days = rows[rows["upwind_fires"] > 0]
        ax.scatter(fire_days["date"], fire_days["mean"], s=14 + 6 * fire_days["upwind_fires"],
                   color=UPWIND_COLOUR, edgecolor="white", linewidth=0.5, zorder=3)
        ax.set_ylim(15, 90)
        ax.set_yticks([25, 50, 75])
        ax.axhline(50, color="#777777", lw=0.6, ls=":")
        ax.text(0.005, 0.93, city, transform=ax.transAxes, color=colour, fontweight="bold", va="top")
        ax.grid(axis="y", alpha=0.2)
    axes[1].set_ylabel("US AQI (daily mean, min–max band)")
    axes[0].text(1.0, 1.02, "Good / Moderate boundary at AQI 50 (dotted)", transform=axes[0].transAxes,
                 ha="right", va="bottom", fontsize=7.5, color="#555555")
    axes[-1].xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    handles = [
        Line2D([], [], color="#555555", lw=1.6, label="Daily mean AQI"),
        Line2D([], [], marker="o", ls="", color=UPWIND_COLOUR, markersize=6,
               label="Day with upwind detections (bigger = more)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.03))
    fig.tight_layout(h_pad=0.4, rect=(0, 0.04, 1, 1))
    save_figure(fig, "fig3_daily_aqi")
    plt.close(fig)


def plot_fire_vs_aqi(daily: pd.DataFrame) -> None:
    """Fig 4 (scatter): upwind detections per day vs how unusual that day's AQI was."""
    rng = np.random.default_rng(RANDOM_SEED)
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7), sharey=True)
    for ax, city in zip(axes, CITY_ORDER):
        rows = daily[daily["city"] == city]
        x = rows["upwind_fires"].to_numpy()
        y = rows["anomaly"].to_numpy()
        jitter = rng.uniform(-0.15, 0.15, len(x))
        ax.axhline(0, color="#999999", lw=0.7)
        ax.scatter(x + jitter, y, s=18, color=CITY_COLOURS[city], alpha=0.75, edgecolor="white", linewidth=0.4)

        flags = x > 0
        rho = spearman(x, y)
        p = permutation_p_value(rows["mean"].to_numpy(), flags, rng)
        mean_fire, mean_none = rows.loc[flags, "mean"].mean(), rows.loc[~flags, "mean"].mean()
        ax.hlines([y[~flags].mean()], -0.4, 0.4, color="black", lw=1.6)
        ax.hlines([y[flags].mean()], 0.6, x.max() + 0.4, color=UPWIND_COLOUR, lw=1.6)
        ax.text(0.97, 0.96, f"Spearman ρ = {rho:+.2f}\nperm. p = {p:.2f}", transform=ax.transAxes,
                ha="right", va="top", fontsize=7.5,
                bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#CCCCCC", lw=0.5))
        ax.set_title(city, color=CITY_COLOURS[city])
        ax.set_xlabel("Upwind detections that day")
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.grid(axis="y", alpha=0.2)

        k = city_key(city)
        stat(f"rho{k}", rho, "{:+.2f}")
        stat(f"p{k}", p, "{:.2f}")
        stat(f"fireDays{k}", int(flags.sum()))
        stat(f"aqiFireDays{k}", mean_fire, "{:.1f}")
        stat(f"aqiNoFireDays{k}", mean_none, "{:.1f}")
        stat(f"aqiGap{k}", mean_fire - mean_none, "{:+.1f}")
    axes[0].set_ylabel("Daily AQI minus city median")
    handles = [
        Line2D([], [], color="black", lw=1.6, label="Mean of days with no upwind detection"),
        Line2D([], [], color=UPWIND_COLOUR, lw=1.6, label="Mean of days with ≥1 upwind detection"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.08))
    fig.tight_layout()
    save_figure(fig, "fig4_fire_vs_aqi")
    plt.close(fig)


# ============================================================ RQ2 figures
def plot_aqi_distribution(aqi: pd.DataFrame) -> None:
    """Fig 5 (violin): how spread out hourly AQI is in each city."""
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    ax.axhspan(0, 50, color="#00E400", alpha=0.09, lw=0)
    ax.axhspan(50, 100, color="#FFFF00", alpha=0.12, lw=0)
    ax.text(3.62, 25, "Good", fontsize=7.5, color="#3A7D3A", va="center")
    ax.text(3.62, 75, "Moderate", fontsize=7.5, color="#8A7A00", va="center")

    groups = [aqi.loc[aqi["city"] == city, "us_aqi"].to_numpy() for city in CITY_ORDER]
    parts = ax.violinplot(groups, positions=[1, 2, 3], widths=0.75, showextrema=False)
    for body, city in zip(parts["bodies"], CITY_ORDER):
        body.set_facecolor(CITY_COLOURS[city])
        body.set_edgecolor("none")
        body.set_alpha(0.6)
    for position, (city, values) in enumerate(zip(CITY_ORDER, groups), start=1):
        q1, median, q3 = np.percentile(values, [25, 50, 75])
        ax.vlines(position, q1, q3, color="#222222", lw=4)
        ax.scatter(position, median, s=18, color="white", zorder=3, edgecolor="#222222", linewidth=0.6)
        steps = np.abs(np.diff(values))
        ax.text(position, values.max() + 3, f"median {median:.0f}\n90% of hour-to-hour\nchanges ≤ {np.percentile(steps, 90):.0f} points",
                ha="center", va="bottom", fontsize=7)
        k = city_key(city)
        stat(f"median{k}", median, "{:.0f}")
        stat(f"iqrLow{k}", q1, "{:.0f}")
        stat(f"iqrHigh{k}", q3, "{:.0f}")
        stat(f"min{k}", values.min(), "{:.0f}")
        stat(f"max{k}", values.max(), "{:.0f}")
        stat(f"good{k}", 100 * np.mean(values <= 50), "{:.0f}")
        stat(f"step90{k}", np.percentile(steps, 90), "{:.0f}")
        stat(f"stepMax{k}", steps.max(), "{:.0f}")
    ax.set_xticks([1, 2, 3], CITY_ORDER)
    ax.set_xlim(0.4, 3.95)
    ax.set_ylim(10, 108)
    ax.set_ylabel("Hourly US AQI")
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    save_figure(fig, "fig5_aqi_distribution")
    plt.close(fig)


def evaluate_trend_rules(aqi: pd.DataFrame) -> pd.DataFrame:
    """Backtest each trend rule: does the label still hold one period later?"""
    results = []
    for hours, threshold in TREND_RULES:
        labels_now, labels_next, change_next = [], [], []
        for _, rows in aqi.groupby("city"):
            values = rows.sort_values("time_utc")["us_aqi"].to_numpy(dtype=float)
            labels = trend_labels(values, hours, threshold)
            labels_now.append(labels[:-hours])
            labels_next.append(labels[hours:])
            change_next.append(values[2 * hours:] - values[hours:-hours])
        now, nxt, change = map(np.concatenate, (labels_now, labels_next, change_next))
        worsening, improving = now == "Worsening", now == "Improving"
        results.append(
            {
                "rule": f"{hours} h / {threshold} pts",
                "hours": hours,
                "threshold": threshold,
                "n_hours": len(now),
                "n_worsening": int(worsening.sum()),
                "n_improving": int(improving.sum()),
                "worsening_held": 100 * np.mean(change[worsening] >= 0),
                "improving_held": 100 * np.mean(change[improving] <= 0),
                "agreement": 100 * np.mean(now == nxt),
                "always_stable": 100 * np.mean(nxt == "Stable"),
            }
        )
    return pd.DataFrame(results)


def plot_trend_rules(rules: pd.DataFrame) -> None:
    """Fig 6 (grouped bar chart): how well each trend rule holds up one period later."""
    metrics = [
        ("worsening_held", "After “Worsening”, AQI kept rising", "#C0392B"),
        ("improving_held", "After “Improving”, AQI kept falling", "#1E8449"),
        ("agreement", "Label matched the next period", "#5B6770"),
    ]
    x = np.arange(len(rules))
    width = 0.26
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    for i, (column, label, colour) in enumerate(metrics):
        bars = ax.bar(x + (i - 1) * width, rules[column], width, color=colour, label=label)
        ax.bar_label(bars, fmt="%.0f%%", fontsize=7.5, label_type="center", color="white", fontweight="bold")
    ax.hlines(rules["always_stable"], x + width / 2, x + 1.5 * width, color="black", lw=2.2,
              zorder=4, label="Score of always saying “Stable”")
    names = {1: "1 h / 5 pts (dashboard rule)", 3: "3 h / 10 pts (first rule)", 6: "6 h / 10 pts"}
    ax.set_xticks(x, [f"{names[r.hours]}\n{r.n_worsening} Worsening · {r.n_improving} Improving"
                      for r in rules.itertuples()])
    ax.set_ylim(0, 105)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_ylabel("% of labelled hours")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.27), ncol=2)
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    save_figure(fig, "fig6_trend_rules")
    plt.close(fig)

    for r in rules.itertuples():
        k = f"R{r.hours}h{r.threshold}"
        k = {"R1h5": "RuleA", "R3h10": "RuleB", "R6h10": "RuleC"}[k]
        stat(f"{k}Worse", r.n_worsening)
        stat(f"{k}Improve", r.n_improving)
        stat(f"{k}WorseHeld", r.worsening_held, "{:.0f}")
        stat(f"{k}ImproveHeld", r.improving_held, "{:.0f}")
        stat(f"{k}Agree", r.agreement, "{:.1f}")
        stat(f"{k}Stable", r.always_stable, "{:.1f}")
    stat("trendHours", int(rules.loc[0, "n_hours"]), "{:,}")


# ============================================================ RQ3 figures
def plot_detection_hours(near: pd.DataFrame, aqi: pd.DataFrame) -> None:
    """Fig 7 (histogram): satellite detections arrive in two short windows per day."""
    unique = near.drop_duplicates(subset=["latitude", "longitude", "detected_at_utc"])
    hours = unique["detected_at_utc"].dt.hour
    counts = np.bincount(hours, minlength=24)
    fig, ax = plt.subplots(figsize=(7.2, 2.25))
    ax.bar(np.arange(24), counts, width=0.85, color="#7F4F24", label="FIRMS detections near the three cities")
    for start, end in [(8, 11), (19, 22)]:
        ax.axvspan(start - 0.5, end + 0.5, color="#F3E5D8", zorder=0)
    covered = aqi.groupby(aqi["time_utc"].dt.hour).size()
    ax.text(15, counts.max() * 0.62,
            f"Hourly AQI has a value in every hour\n({int(covered.min())} values for each hour of the day)",
            ha="center", va="center", fontsize=8, color="#0072B2")
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlim(-0.6, 23.6)
    ax.set_xlabel("Hour of detection (UTC)")
    ax.set_ylabel("Number of detections")
    ax.legend(loc="upper left")
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    save_figure(fig, "fig7_detection_hours")
    plt.close(fig)

    empty_hours = int(np.sum(counts == 0))
    windows = counts[8:12].sum() + counts[19:23].sum()
    stat("detectionsUnique", len(unique))
    stat("emptyHours", empty_hours)
    stat("windowShare", 100 * windows / counts.sum(), "{:.0f}")
    stat("morningShare", 100 * counts[8:12].sum() / counts.sum(), "{:.0f}")
    stat("eveningShare", 100 * counts[19:23].sum() / counts.sum(), "{:.0f}")


def plot_lag_heatmap(daily: pd.DataFrame) -> None:
    """Fig 8 (heatmap): correlation between upwind detections and AQI some days earlier/later."""
    matrix = np.zeros((len(CITY_ORDER), len(LAGS)))
    for i, city in enumerate(CITY_ORDER):
        rows = daily[daily["city"] == city].set_index("date").sort_index()
        for j, lag in enumerate(LAGS):
            matrix[i, j] = spearman(rows["upwind_fires"], rows["mean"].shift(-lag))

    fig, ax = plt.subplots(figsize=(7.2, 2.25))
    image = ax.imshow(matrix, cmap="RdBu_r", vmin=-0.5, vmax=0.5, aspect="auto")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            ax.text(j, i, f"{matrix[i, j]:+.2f}", ha="center", va="center", fontsize=8,
                    color="white" if abs(matrix[i, j]) > 0.32 else "#222222")
    ax.set_xticks(range(len(LAGS)), [f"{lag:+d}" if lag else "0\n(same day)" for lag in LAGS])
    ax.set_yticks(range(len(CITY_ORDER)), CITY_ORDER)
    ax.set_xlabel("Lag in days (AQI day minus fire day; negative = AQI measured before the detections)")
    for spine in ax.spines.values():
        spine.set_visible(False)
    bar = fig.colorbar(image, ax=ax, pad=0.015, fraction=0.04)
    bar.set_label("Spearman ρ", fontsize=8)
    bar.ax.tick_params(labelsize=7)
    fig.tight_layout()
    save_figure(fig, "fig8_lag_heatmap")
    plt.close(fig)

    for i, city in enumerate(CITY_ORDER):
        k = city_key(city)
        best = int(np.nanargmax(np.abs(matrix[i])))
        stat(f"lagBest{k}", list(LAGS)[best], "{:+d}")
        stat(f"lagBestRho{k}", matrix[i, best], "{:+.2f}")
        stat(f"lagZero{k}", matrix[i, list(LAGS).index(0)], "{:+.2f}")
    stat("lagMaxAbs", np.nanmax(np.abs(matrix)), "{:.2f}")


# ================================================================ summaries
def dataset_stats(aqi: pd.DataFrame, weather: pd.DataFrame, fires: pd.DataFrame, near: pd.DataFrame) -> None:
    stat("aqiRows", len(aqi), "{:,}")
    stat("weatherRows", len(weather), "{:,}")
    stat("fireRows", len(fires), "{:,}")
    stat("nearRows", len(near), "{:,}")
    stat("upwindRows", int(near["upwind"].sum()))
    stat("upwindShare", 100 * near["upwind"].mean(), "{:.0f}")
    start, end = aqi["time_utc"].min(), aqi["time_utc"].max()
    stat("studyStart", f"{start.day} {start:%B %Y}")
    stat("studyEnd", f"{end.day} {end:%B %Y}")
    stat("studyDays", (end.normalize() - start.normalize()).days + 1)
    stat("hoursPerCity", len(aqi) // len(CITY_ORDER), "{:,}")
    for city in CITY_ORDER:
        rows = near[near["city"] == city]
        k = city_key(city)
        stat(f"near{k}", len(rows))
        stat(f"up{k}", int(rows["upwind"].sum()))
        stat(f"upShare{k}", 100 * rows["upwind"].mean(), "{:.0f}")


def write_stats_file() -> None:
    """Write every quoted number as a LaTeX macro, e.g. \\stat{rhoSea}."""
    lines = ["% Generated by python/generate_all_figures.py -- do not edit by hand.",
             "\\makeatletter"]
    for name, value in sorted(STATS.items()):
        safe = value.replace("%", "\\%")
        lines.append(f"\\@namedef{{aqistat@{name}}}{{{safe}}}")
    lines.append("\\makeatother")
    lines.append("\\newcommand{\\stat}[1]{\\csname aqistat@#1\\endcsname}")
    (FIGURE_DIR / "stats.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    apply_style()
    aqi, weather, fires = load_inputs()
    near = fires_near_cities(fires, weather)
    daily = daily_table(aqi, near)

    dataset_stats(aqi, weather, fires, near)
    plot_fire_map(near)
    plot_wind_rose(weather)
    plot_daily_aqi(daily)
    plot_fire_vs_aqi(daily)
    plot_aqi_distribution(aqi)
    rules = evaluate_trend_rules(aqi)
    plot_trend_rules(rules)
    plot_detection_hours(near, aqi)
    plot_lag_heatmap(daily)

    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    rules.round(2).to_csv(FIGURE_DIR / "trend_rule_backtest.csv", index=False)
    daily.to_csv(FIGURE_DIR / "daily_city_summary.csv", index=False)
    write_stats_file()
    print(f"Generated 8 report figures and {len(STATS)} report numbers in {FIGURE_DIR.relative_to(FIGURE_DIR.parents[1])}/")


if __name__ == "__main__":
    main()
