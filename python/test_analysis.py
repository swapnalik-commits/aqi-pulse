"""Small tests for the geometry used in the wildfire analysis.

These tests use simple synthetic coordinates only to verify helper functions;
report figures must still use the real CSV data in data/.
"""

import sys
import unittest
from pathlib import Path

# Allow this file to be run from the project root without installing a package.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np

from common import (
    DATA_DIR,
    angular_difference,
    bearing_degrees,
    fire_is_upwind,
    haversine_km,
    read_polygon_shapefile,
    trend_labels,
)


class GeometryTests(unittest.TestCase):
    def test_same_point_has_zero_distance(self):
        self.assertAlmostEqual(haversine_km(34.05, -118.24, 34.05, -118.24), 0.0, places=6)

    def test_bearing_due_north(self):
        self.assertAlmostEqual(bearing_degrees(0, 0, 1, 0), 0.0, places=6)

    def test_angular_difference_wraps_at_north(self):
        self.assertEqual(angular_difference(350, 10), 20)

    def test_upwind_check_uses_fire_to_city_direction(self):
        # Fire is directly south of the city, so wind moving north should carry
        # air from the fire toward the city.
        self.assertTrue(fire_is_upwind(33.0, -118.0, 34.0, -118.0, 0.0))
        self.assertFalse(fire_is_upwind(33.0, -118.0, 34.0, -118.0, 180.0))


class TrendRuleTests(unittest.TestCase):
    def test_labels_match_dashboard_rule(self):
        # Same rule as js/trend.js: change must be MORE than the threshold.
        values = np.array([50, 56, 56, 50, 45, 39])
        labels = trend_labels(values, hours=1, threshold=5)
        self.assertEqual(list(labels), ["Worsening", "Stable", "Improving", "Stable", "Improving"])

    def test_longer_window_compares_further_back(self):
        values = np.array([50, 52, 54, 61])
        self.assertEqual(list(trend_labels(values, hours=3, threshold=10)), ["Worsening"])


class MapReaderTests(unittest.TestCase):
    def test_world_map_has_rings_in_lon_lat_range(self):
        rings = read_polygon_shapefile(DATA_DIR / "countries.shp")
        self.assertGreater(len(rings), 100)
        for ring in rings:
            self.assertTrue((np.abs(ring[:, 0]) <= 180.0001).all())
            self.assertTrue((np.abs(ring[:, 1]) <= 90.0001).all())


class SpearmanTests(unittest.TestCase):
    """Check our pandas-only Spearman against values computed with SciPy."""

    def test_matches_scipy_with_ties(self):
        from generate_all_figures import spearman
        # SciPy's spearmanr gives 0.8207826816681233 for these lists (note the tie at 7).
        self.assertAlmostEqual(spearman([1, 2, 3, 4, 5], [5, 6, 7, 8, 7]), 0.8207826816681233, places=10)

    def test_perfect_rank_agreement(self):
        from generate_all_figures import spearman
        self.assertAlmostEqual(spearman([3, 1, 2, 5, 4], [30, 10, 20, 50, 40]), 1.0, places=10)

    def test_missing_values_are_dropped_in_pairs(self):
        from generate_all_figures import spearman
        # The NaN pair is removed first, leaving a perfect monotone relationship.
        self.assertAlmostEqual(spearman([1, 2, 3, 4, float("nan")], [2, 4, 6, 9, 1]), 1.0, places=10)


if __name__ == "__main__":
    unittest.main()
