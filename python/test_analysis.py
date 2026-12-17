"""Small tests for the geometry used in the wildfire analysis.

These tests use simple synthetic coordinates only to verify helper functions;
report figures must still use the real CSV data in data/.
"""

import sys
import unittest
from pathlib import Path

# Allow this file to be run from the project root without installing a package.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import angular_difference, bearing_degrees, fire_is_upwind, haversine_km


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


if __name__ == "__main__":
    unittest.main()
