
import unittest
import pandas as pd

from src.analytics.energy_consumption import (
    load_vehicle_profiles
)

from src.recommendation.dynamic_rerouting import (
    evaluate_remaining_journey
)


class TestDynamicRerouting(unittest.TestCase):

    def setUp(self):

        self.vehicle = load_vehicle_profiles()[
            "standard_ev"
        ]

        self.elevation = pd.DataFrame({
            "distance_along_route_km": [0, 25, 50, 75, 100],
            "smoothed_elevation_m": [100, 100, 100, 100, 100]
        })

    def test_destination_reachable(self):

        result = evaluate_remaining_journey(
            self.vehicle,
            80,
            self.elevation,
            50,
            50
        )

        self.assertEqual(
            result["destination_reachability"],
            "WITHIN_RESERVE_MODEL"
        )

    def test_destination_unreachable(self):

        result = evaluate_remaining_journey(
            self.vehicle,
            10,
            self.elevation,
            25,
            75
        )

        self.assertEqual(
            result["destination_reachability"],
            "UNREACHABLE"
        )

    def test_remaining_energy(self):

        result = evaluate_remaining_journey(
            self.vehicle,
            80,
            self.elevation,
            50,
            50
        )

        self.assertAlmostEqual(
            result["remaining_energy_required_kwh"],
            8,
            places=2
        )

    def test_invalid_station_position(self):

        with self.assertRaises(ValueError):

            evaluate_remaining_journey(
                self.vehicle,
                80,
                self.elevation,
                120,
                20
            )

    def test_destination_at_station(self):

        result = evaluate_remaining_journey(
            self.vehicle,
            80,
            self.elevation,
            100,
            0
        )

        self.assertEqual(
            result["destination_soc_percent"],
            80
        )

    def test_uphill_remaining_journey(self):

        elevation = self.elevation.copy()

        elevation["smoothed_elevation_m"] = [
            100, 200, 300, 400, 500
        ]

        result = evaluate_remaining_journey(
            self.vehicle,
            80,
            elevation,
            50,
            50
        )

        self.assertGreater(
            result["remaining_energy_required_kwh"],
            8
        )


if __name__ == "__main__":
    unittest.main()
