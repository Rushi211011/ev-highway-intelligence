import unittest

from datetime import datetime, timezone, timedelta
from unittest.mock import patch

from app.backend.services.journey_state import (
    JourneyStateManager,
    JourneyNotFoundError,
    JourneyCapacityError,
    RefreshInProgressError,
    RefreshCooldownError
)


SERVICE = "app.backend.services.journey_state"


class TestJourneyState(unittest.TestCase):

    def setUp(self):

        self.manager = JourneyStateManager()

        self.now = datetime.now(timezone.utc)

        self.journey = {

            "request": {
                "vehicle_profile": "standard_ev",
                "starting_soc_percent": 65,
                "departure_time": (
                    self.now + timedelta(minutes=15)
                ).isoformat()
            },

            "preferred_station": {
                "station_name": "ChargeZone"
            },

            "metadata": {
                "limitations": []
            }
        }

    def test_create_journey(self):

        result = self.manager.create(self.journey)

        self.assertIn("journey_id", result)

        self.assertIn("journey_expires_at", result)

        self.assertEqual(self.manager.count(), 1)

    def test_unique_journey_ids(self):

        first = self.manager.create(self.journey)

        second = self.manager.create(self.journey)

        self.assertNotEqual(
            first["journey_id"],
            second["journey_id"]
        )

    def test_retrieve_journey(self):

        created = self.manager.create(self.journey)

        retrieved = self.manager.get(
            created["journey_id"]
        )

        self.assertEqual(created, retrieved)

    def test_invalid_journey_id(self):

        with self.assertRaises(JourneyNotFoundError):

            self.manager.get("invalid-id")

    def test_data_integrity(self):

        created = self.manager.create(self.journey)

        journey_id = created["journey_id"]

        created["request"]["starting_soc_percent"] = 100

        retrieved = self.manager.get(journey_id)

        self.assertEqual(
            retrieved["request"]["starting_soc_percent"],
            65
        )

    def test_journey_expiry(self):

        created = self.manager.create(self.journey)

        future = self.now + timedelta(minutes=16)

        with patch.object(
            self.manager,
            "_now",
            return_value=future
        ):

            with self.assertRaises(JourneyNotFoundError):

                self.manager.get(
                    created["journey_id"]
                )

            self.assertEqual(
                self.manager.count(),
                0
            )

    def test_begin_refresh(self):

        created = self.manager.create(self.journey)

        result = self.manager.begin_refresh(
            created["journey_id"]
        )

        self.assertEqual(
            result["journey_id"],
            created["journey_id"]
        )

    def test_concurrent_refresh_blocked(self):

        created = self.manager.create(self.journey)

        journey_id = created["journey_id"]

        self.manager.begin_refresh(journey_id)

        with self.assertRaises(RefreshInProgressError):

            self.manager.begin_refresh(journey_id)

    def test_complete_refresh(self):

        created = self.manager.create(self.journey)

        journey_id = created["journey_id"]

        updated = self.manager.begin_refresh(
            journey_id
        )

        updated["preferred_station"] = {
            "station_name": "Zeon"
        }

        result = self.manager.complete_refresh(
            journey_id,
            updated
        )

        self.assertEqual(
            result["preferred_station"]["station_name"],
            "Zeon"
        )

        stored = self.manager.get(journey_id)

        self.assertEqual(
            stored["preferred_station"]["station_name"],
            "Zeon"
        )

    def test_refresh_cooldown(self):

        created = self.manager.create(self.journey)

        journey_id = created["journey_id"]

        updated = self.manager.begin_refresh(
            journey_id
        )

        self.manager.complete_refresh(
            journey_id,
            updated
        )

        with self.assertRaises(
            RefreshCooldownError
        ) as context:

            self.manager.begin_refresh(journey_id)

        self.assertGreater(
            context.exception.retry_after,
            0
        )

    def test_refresh_after_cooldown(self):

        created = self.manager.create(self.journey)

        journey_id = created["journey_id"]

        updated = self.manager.begin_refresh(
            journey_id
        )

        self.manager.complete_refresh(
            journey_id,
            updated
        )

        future = self.now + timedelta(seconds=65)

        with patch.object(
            self.manager,
            "_now",
            return_value=future
        ):

            result = self.manager.begin_refresh(
                journey_id
            )

            self.assertEqual(
                result["journey_id"],
                journey_id
            )

    def test_cancel_refresh(self):

        created = self.manager.create(self.journey)

        journey_id = created["journey_id"]

        self.manager.begin_refresh(journey_id)

        self.manager.cancel_refresh(journey_id)

        # Failed requests still respect the cooldown.

        with self.assertRaises(RefreshCooldownError):

            self.manager.begin_refresh(journey_id)

        future = self.now + timedelta(seconds=65)

        with patch.object(
            self.manager,
            "_now",
            return_value=future
        ):

            result = self.manager.begin_refresh(
                journey_id
            )

            self.assertEqual(
                result["journey_id"],
                journey_id
            )

    def test_storage_capacity(self):

        with patch(
            f"{SERVICE}.MAX_STORED_JOURNEYS",
            2
        ):

            self.manager.create(self.journey)

            self.manager.create(self.journey)

            with self.assertRaises(
                JourneyCapacityError
            ):

                self.manager.create(self.journey)

    def test_expired_departure_rejected(self):

        self.journey["request"]["departure_time"] = (
            self.now - timedelta(minutes=1)
        ).isoformat()

        with self.assertRaises(ValueError):

            self.manager.create(self.journey)

    def test_expiry_during_refresh(self):

        created = self.manager.create(self.journey)

        journey_id = created["journey_id"]

        updated = self.manager.begin_refresh(
            journey_id
        )

        future = self.now + timedelta(minutes=16)

        with patch.object(
            self.manager,
            "_now",
            return_value=future
        ):

            with self.assertRaises(
                JourneyNotFoundError
            ):

                self.manager.complete_refresh(
                    journey_id,
                    updated
                )

            self.assertEqual(
                self.manager.count(),
                0
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
    