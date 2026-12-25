
import unittest

from src.analytics.effective_waiting_time import (
    calculate_charging_time,
    calculate_effective_waiting_time
)


class TestEffectiveWaitingTime(unittest.TestCase):

    def test_energy_required(self):
        result = calculate_charging_time(
            45, 15, 80, 60, 50
        )

        self.assertAlmostEqual(
            result["energy_required_kwh"], 29.25
        )

    def test_charging_time(self):
        result = calculate_charging_time(
            45, 15, 80, 60, 50
        )

        self.assertAlmostEqual(
            result["charging_time_minutes"], 48.75
        )

    def test_vehicle_power_limit(self):
        result = calculate_charging_time(
            45, 15, 80, 150, 50
        )

        self.assertAlmostEqual(
            result["effective_power_kw"], 36
        )

    def test_faster_charger(self):
        slow = calculate_charging_time(
            45, 15, 80, 25, 100
        )

        fast = calculate_charging_time(
            45, 15, 80, 100, 100
        )

        self.assertLess(
            fast["charging_time_minutes"],
            slow["charging_time_minutes"]
        )

    def test_no_charging_required(self):
        result = calculate_charging_time(
            45, 80, 80, 60, 50
        )

        self.assertEqual(
            result["charging_time_minutes"], 0
        )

    def test_effective_waiting_time(self):
        result = calculate_effective_waiting_time(
            20, 8, 15, 48.75
        )

        self.assertAlmostEqual(
            result["effective_waiting_time_minutes"],
            71.75
        )

    def test_completion_time(self):
        result = calculate_effective_waiting_time(
            20, 8, 15, 48.75
        )

        self.assertAlmostEqual(
            result["time_until_charging_completed"],
            83.75
        )

    def test_zero_queue(self):
        result = calculate_effective_waiting_time(
            20, 8, 0, 30
        )

        self.assertEqual(
            result["effective_waiting_time_minutes"], 38
        )

    def test_invalid_charger_power(self):
        with self.assertRaises(ValueError):
            calculate_charging_time(
                45, 15, 80, 0, 50
            )

    def test_negative_queue(self):
        with self.assertRaises(ValueError):
            calculate_effective_waiting_time(
                20, 8, -5, 30
            )

    def test_invalid_soc(self):
        with self.assertRaises(ValueError):
            calculate_charging_time(
                45, 110, 80, 60, 50
            )


if __name__ == "__main__":
    unittest.main()
