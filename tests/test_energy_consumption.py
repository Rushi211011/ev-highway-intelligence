
import unittest

from src.analytics.energy_consumption import (
    load_vehicle_profiles,
    calculate_energy
)


class TestEnergyConsumption(unittest.TestCase):

    def setUp(self):
        self.vehicle = load_vehicle_profiles()["standard_ev"]

    def test_flat_road_consumption(self):
        result = calculate_energy(self.vehicle, 80, 50)
        self.assertAlmostEqual(result["total_energy_kwh"], 8)

    def test_uphill_consumption(self):
        flat = calculate_energy(self.vehicle, 80, 50)
        uphill = calculate_energy(
            self.vehicle, 80, 50,
            elevation_gain_m=300
        )
        self.assertGreater(
            uphill["total_energy_kwh"],
            flat["total_energy_kwh"]
        )

    def test_regenerative_braking(self):
        result = calculate_energy(
            self.vehicle, 80, 50,
            elevation_loss_m=300
        )
        self.assertGreater(
            result["regenerative_energy_kwh"], 0
        )
        self.assertLess(result["total_energy_kwh"], 8)

    def test_traffic_consumption(self):
        result = calculate_energy(
            self.vehicle, 80, 50,
            traffic_delay_minutes=30
        )
        self.assertAlmostEqual(
            result["traffic_energy_kwh"], 0.6
        )

    def test_reachable_station(self):
        result = calculate_energy(self.vehicle, 80, 20)
        self.assertEqual(
            result["reachability_status"],
            "WITHIN_RESERVE_MODEL"
        )

    def test_below_reserve(self):
        result = calculate_energy(self.vehicle, 20, 40)
        self.assertEqual(
            result["reachability_status"],
            "BELOW_RESERVE"
        )

    def test_unreachable_station(self):
        result = calculate_energy(self.vehicle, 10, 100)
        self.assertEqual(
            result["reachability_status"],
            "UNREACHABLE"
        )

    def test_invalid_soc(self):
        with self.assertRaises(ValueError):
            calculate_energy(self.vehicle, 110, 50)

    def test_negative_distance(self):
        with self.assertRaises(ValueError):
            calculate_energy(self.vehicle, 80, -50)

    def test_zero_distance(self):
        result = calculate_energy(self.vehicle, 80, 0)
        self.assertEqual(result["total_energy_kwh"], 0)
        self.assertEqual(result["arrival_soc_percent"], 80)

    def test_regeneration_limit(self):
        result = calculate_energy(
            self.vehicle, 80, 1,
            elevation_loss_m=1000
        )
        self.assertGreaterEqual(
            result["total_energy_kwh"], 0
        )

    def test_invalid_elevation(self):
        with self.assertRaises(ValueError):
            calculate_energy(
                self.vehicle, 80, 50,
                elevation_gain_m=-100
            )


if __name__ == "__main__":
    unittest.main()
