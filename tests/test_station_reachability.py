
import unittest
import pandas as pd

from src.analytics.energy_consumption import (
    load_vehicle_profiles
)

from src.analytics.station_reachability import (
    simulate_journey,
    build_segments
)


class TestStationReachability(unittest.TestCase):

    def setUp(self):
        self.vehicle = load_vehicle_profiles()["standard_ev"]

    def test_reachable_station(self):
        result = simulate_journey(
            self.vehicle,
            80,
            [{"distance_km": 20}]
        )

        self.assertEqual(
            result["reachability_status"],
            "WITHIN_RESERVE_MODEL"
        )

    def test_below_reserve(self):
        result = simulate_journey(
            self.vehicle,
            20,
            [{"distance_km": 40}]
        )

        self.assertEqual(
            result["reachability_status"],
            "BELOW_RESERVE"
        )

    def test_unreachable_station(self):
        result = simulate_journey(
            self.vehicle,
            10,
            [{"distance_km": 100}]
        )

        self.assertEqual(
            result["reachability_status"],
            "UNREACHABLE"
        )

    def test_multiple_segments(self):
        result = simulate_journey(
            self.vehicle,
            80,
            [
                {"distance_km": 10},
                {"distance_km": 20}
            ]
        )

        self.assertAlmostEqual(
            result["estimated_energy_kwh"],
            4.8,
            places=2
        )

    def test_uphill_depletion(self):
        result = simulate_journey(
            self.vehicle,
            5,
            [
                {"distance_km": 10, "gain_m": 500},
                {"distance_km": 10, "loss_m": 500}
            ]
        )

        self.assertEqual(
            result["reachability_status"],
            "UNREACHABLE"
        )

    def test_partial_segment(self):
        elevation = pd.DataFrame({
            "distance_along_route_km": [0, 1, 2],
            "adjusted_elevation_change_m": [0, 100, -50]
        })

        segments = build_segments(
            elevation, 0.5, 0.5, 0
        )

        self.assertAlmostEqual(
            segments[0]["gain_m"], 50
        )

    def test_detour_distance(self):
        elevation = pd.DataFrame({
            "distance_along_route_km": [0, 1, 2],
            "adjusted_elevation_change_m": [0, 10, -10]
        })

        segments = build_segments(
            elevation, 2, 3, 5
        )

        self.assertAlmostEqual(
            sum(s["distance_km"] for s in segments),
            3
        )

        self.assertAlmostEqual(
            sum(s["delay_minutes"] for s in segments),
            5
        )


if __name__ == "__main__":
    unittest.main()
