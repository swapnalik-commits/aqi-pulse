"""Shared helpers for the AQI Pulse report analysis.

Everything that more than one script needs lives here: file paths, the study
cities, the geometry used to decide whether a fire is upwind, the trend rule,
a tiny shapefile reader for the background map, and the figure style.
"""

from __future__ import annotations

from pathlib import Path
import math
import struct

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
FIGURE_DIR = PROJECT_ROOT / "report" / "figures"

CITY_COORDS = {
    "Los Angeles": (34.05, -118.24),
    "Denver": (39.74, -104.99),
    "Seattle": (47.61, -122.33),
}
CITY_ORDER = list(CITY_COORDS)

# Okabe-Ito colours: readable for people with colour-vision deficiencies.
# Same colours as the dashboard (js/extra-plots.js and js/fires.js), so the report matches the website.
CITY_COLOURS = {"Los Angeles": "#1d4ed8", "Denver": "#be123c", "Seattle": "#6d28d9"}
UPWIND_COLOUR = "#c2410c"
OTHER_COLOUR = "#fdba74"

# Official US EPA AQI category colours (used only as faint background bands).
AQI_BANDS = [
    (0, 50, "Good", "#00E400"),
    (50, 100, "Moderate", "#FFFF00"),
    (100, 150, "Unhealthy for\nsensitive groups", "#FF7E00"),
]

EARTH_RADIUS_KM = 6371.0
SEARCH_RADIUS_KM = 275.0
UPWIND_TOLERANCE_DEG = 45.0


# ---------------------------------------------------------------- data files
def require_columns(frame: pd.DataFrame, required: set[str], source_name: str) -> None:
    """Raise a readable error when an input CSV is missing required columns."""
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"{source_name} is missing required column(s): {', '.join(missing)}")


def read_csv(name: str, date_columns: tuple[str, ...] = ()) -> pd.DataFrame:
    """Read one project CSV from data/ and parse its datetime columns as UTC."""
    path = DATA_DIR / name
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing {path.relative_to(PROJECT_ROOT)}. See data/README.md for the expected format."
        )
    frame = pd.read_csv(path)
    for column in date_columns:
        if column in frame.columns:
            frame[column] = pd.to_datetime(frame[column], utc=True, errors="coerce")
    return frame


def save_figure(fig, filename: str) -> Path:
    """Save a report figure as a vector PDF (used by LaTeX) and a PNG preview."""
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = FIGURE_DIR / f"{filename}.pdf"
    fig.savefig(pdf_path, bbox_inches="tight")
    fig.savefig(FIGURE_DIR / f"{filename}.png", dpi=200, bbox_inches="tight")
    return pdf_path


# ------------------------------------------------------------------ geometry
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two latitude/longitude points."""
    lat1_r, lon1_r, lat2_r, lon2_r = map(math.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def bearing_degrees(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compass bearing from point 1 to point 2, in degrees clockwise from north."""
    lat1_r, lat2_r = math.radians(lat1), math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    y = math.sin(dlon) * math.cos(lat2_r)
    x = math.cos(lat1_r) * math.sin(lat2_r) - math.sin(lat1_r) * math.cos(lat2_r) * math.cos(dlon)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def angular_difference(a: float, b: float) -> float:
    """Smallest absolute angle between two headings."""
    return abs((a - b + 180) % 360 - 180)


def fire_is_upwind(
    fire_lat: float,
    fire_lon: float,
    city_lat: float,
    city_lon: float,
    wind_toward_deg: float,
    tolerance_deg: float = UPWIND_TOLERANCE_DEG,
) -> bool:
    """True when the wind is moving from the fire toward the city (within the tolerance)."""
    fire_to_city = bearing_degrees(fire_lat, fire_lon, city_lat, city_lon)
    return angular_difference(fire_to_city, wind_toward_deg) <= tolerance_deg


# --------------------------------------------------------------- trend rule
def trend_labels(values: np.ndarray, hours: int, threshold: float) -> np.ndarray:
    """Label each hour from the change since `hours` earlier (same rule as js/trend.js).

    Returns an array aligned with values[hours:]: "Worsening" if the AQI rose by
    more than the threshold, "Improving" if it fell by more, otherwise "Stable".
    """
    change = values[hours:] - values[:-hours]
    return np.where(change > threshold, "Worsening", np.where(change < -threshold, "Improving", "Stable"))


# ----------------------------------------------------------- map background
def read_polygon_shapefile(path: Path) -> list[np.ndarray]:
    """Read the rings of a polygon shapefile (.shp) as (n, 2) lon/lat arrays.

    The course world map (countries.shp) only needs outlines, so this small
    reader avoids an extra geopandas dependency. It supports shape type 5
    (Polygon), which is what the file uses.
    """
    data = path.read_bytes()
    file_length = struct.unpack(">i", data[24:28])[0] * 2
    if struct.unpack("<i", data[32:36])[0] != 5:
        raise ValueError(f"{path.name} is not a polygon shapefile.")

    rings: list[np.ndarray] = []
    offset = 100
    while offset < file_length:
        content_length = struct.unpack(">i", data[offset + 4 : offset + 8])[0] * 2
        record = offset + 8
        if struct.unpack("<i", data[record : record + 4])[0] == 5:
            num_parts, num_points = struct.unpack("<2i", data[record + 36 : record + 44])
            parts = struct.unpack(f"<{num_parts}i", data[record + 44 : record + 44 + 4 * num_parts])
            start = record + 44 + 4 * num_parts
            points = np.frombuffer(data, dtype="<f8", count=2 * num_points, offset=start).reshape(-1, 2)
            bounds = list(parts) + [num_points]
            rings.extend(points[bounds[i] : bounds[i + 1]] for i in range(num_parts))
        offset = record + content_length
    return rings


# -------------------------------------------------------------- figure style
def apply_style() -> None:
    """One consistent, quiet style for every report figure."""
    import matplotlib as mpl

    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.titleweight": "bold",
            "axes.labelsize": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#444444",
            "axes.labelcolor": "#222222",
            "xtick.color": "#333333",
            "ytick.color": "#333333",
            "legend.fontsize": 8,
            "legend.frameon": False,
            "figure.dpi": 110,
            "savefig.dpi": 200,
            "pdf.fonttype": 42,
        }
    )
