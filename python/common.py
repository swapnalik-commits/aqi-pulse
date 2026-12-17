"""Small shared helpers for the report figure scripts.

The goal of this module is to keep repeated data-cleaning and geometry logic in
one place without hiding the analysis behind a large framework.
"""

from __future__ import annotations

from pathlib import Path
import math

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

EARTH_RADIUS_KM = 6371.0
SEARCH_RADIUS_KM = 275.0
UPWIND_TOLERANCE_DEG = 45.0


def require_columns(frame: pd.DataFrame, required: set[str], source_name: str) -> None:
    """Raise a readable error when an input CSV is missing required columns."""
    missing = sorted(required - set(frame.columns))
    if missing:
        joined = ", ".join(missing)
        raise ValueError(f"{source_name} is missing required column(s): {joined}")


def read_csv(name: str, date_columns: tuple[str, ...] = ()) -> pd.DataFrame:
    """Read one project CSV from data/ and parse requested datetime columns."""
    path = DATA_DIR / name
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing {path.relative_to(PROJECT_ROOT)}. "
            "See data/README.md for the expected file format."
        )

    frame = pd.read_csv(path)
    for column in date_columns:
        if column in frame.columns:
            frame[column] = pd.to_datetime(frame[column], utc=True, errors="coerce")
    return frame


def save_figure(fig, filename: str) -> Path:
    """Save a report figure as both PDF and PNG and return the PDF path."""
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = FIGURE_DIR / f"{filename}.pdf"
    png_path = FIGURE_DIR / f"{filename}.png"
    fig.savefig(pdf_path, bbox_inches="tight")
    fig.savefig(png_path, dpi=180, bbox_inches="tight")
    return pdf_path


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
    """Return True when the fire-to-city bearing roughly matches wind movement."""
    fire_to_city = bearing_degrees(fire_lat, fire_lon, city_lat, city_lon)
    return angular_difference(fire_to_city, wind_toward_deg) <= tolerance_deg
