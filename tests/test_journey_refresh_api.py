import unittest

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from uuid import uuid4

import requests

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.backend.routers.journeys import router

from app.backend.services.journey_state import (
    JourneyStateManager
)


ROUTER = "app.backend.routers.journeys"


class TestJourneyRefreshAPI(unittest.TestCase):

    def setUp(self):

        self.app = FastAPI()

        self.app.include_router(router)

        self.client = TestClient(self.app)

        self.manager = JourneyStateManager()

        self.environment_patch = patch.dict(
            "os.environ",
            {"ENABLE_JOURNEY_REFRESH": "true"}
        )

        self.state_patch = patch(
            f"{ROUTER}.journey_state",
            self.manager
        )

        self.environment_patch.start()
        self.state_patch.start()

        self.addCleanup(self.environment_patch.stop)
        self.addCleanup(self.state_patch.stop)
        self.addCleanup(self.client.close)

        self.journey = {

            "status": "success",

            "journey_status": "CHARGING_STOP_RECOMMENDED",

            "request": {

                "vehicle_profile": "standard_ev",

                "starting_soc_percent": 65,

                "departure_time": (
                    datetime.now(timezone.utc)
                    + timedelta(minutes=15)
                ).isoformat()
            },

            "preferred_station": {
                "tomtom_station_id": "station_1",
                "station_name": "ChargeZone"
            },

            "metadata": {
                "limitations": []
            }
        }

    def create_journey(self):

        return self.manager.create(self.journey)

    def mock_refresh(self, journey):

        updated = deepcopy(journey)

        updated["preferred_station"] = {
            "tomtom_station_id": "station_2",
            "station_name": "Zeon"
        }

        updated["refresh"] = {
            "recommendation_changed": True,
            "change_type": "STATION_CHANGED"
        }

        return updated

    def test_successful_refresh(self):

        created = self.create_journey()

        with patch(
            f"{ROUTER}.refresh_journey",
            side_effect=self.mock_refresh
        ):

            response = self.client.post(
                "/api/journeys/refresh",
                json={
                    "journey_id": created["journey_id"]
                }
            )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["preferred_station"]["station_name"],
            "Zeon"
        )

        self.assertTrue(
            data["refresh"]["recommendation_changed"]
        )

    def test_invalid_uuid(self):

        response = self.client.post(
            "/api/journeys/refresh",
            json={"journey_id": "invalid-id"}
        )

        self.assertEqual(response.status_code, 422)

    def test_missing_journey_id(self):

        response = self.client.post(
            "/api/journeys/refresh",
            json={}
        )

        self.assertEqual(response.status_code, 422)

    def test_unknown_journey(self):

        response = self.client.post(
            "/api/journeys/refresh",
            json={"journey_id": str(uuid4())}
        )

        self.assertEqual(response.status_code, 404)

    def test_refresh_disabled(self):

        with patch.dict(
            "os.environ",
            {"ENABLE_JOURNEY_REFRESH": "false"}
        ):

            response = self.client.post(
                "/api/journeys/refresh",
                json={"journey_id": str(uuid4())}
            )

        self.assertEqual(response.status_code, 503)

    def test_concurrent_refresh(self):

        created = self.create_journey()

        journey_id = created["journey_id"]

        self.manager.begin_refresh(journey_id)

        response = self.client.post(
            "/api/journeys/refresh",
            json={"journey_id": journey_id}
        )

        self.assertEqual(response.status_code, 409)

    def test_refresh_cooldown(self):

        created = self.create_journey()

        journey_id = created["journey_id"]

        with patch(
            f"{ROUTER}.refresh_journey",
            side_effect=self.mock_refresh
        ):

            first = self.client.post(
                "/api/journeys/refresh",
                json={"journey_id": journey_id}
            )

            second = self.client.post(
                "/api/journeys/refresh",
                json={"journey_id": journey_id}
            )

        self.assertEqual(first.status_code, 200)

        self.assertEqual(second.status_code, 429)

        self.assertIn(
            "Retry-After",
            second.headers
        )

    def test_provider_timeout(self):

        created = self.create_journey()

        with patch(
            f"{ROUTER}.refresh_journey",
            side_effect=requests.Timeout
        ):

            response = self.client.post(
                "/api/journeys/refresh",
                json={
                    "journey_id": created["journey_id"]
                }
            )

        self.assertEqual(response.status_code, 504)

    def test_provider_failure(self):

        created = self.create_journey()

        with patch(
            f"{ROUTER}.refresh_journey",
            side_effect=requests.RequestException
        ):

            response = self.client.post(
                "/api/journeys/refresh",
                json={
                    "journey_id": created["journey_id"]
                }
            )

        self.assertEqual(response.status_code, 502)

    def test_failed_refresh_releases_lock(self):

        created = self.create_journey()

        journey_id = created["journey_id"]

        with patch(
            f"{ROUTER}.refresh_journey",
            side_effect=RuntimeError
        ):

            first = self.client.post(
                "/api/journeys/refresh",
                json={"journey_id": journey_id}
            )

        second = self.client.post(
            "/api/journeys/refresh",
            json={"journey_id": journey_id}
        )

        self.assertEqual(first.status_code, 502)

        self.assertEqual(second.status_code, 429)

    def test_no_store_header(self):

        created = self.create_journey()

        with patch(
            f"{ROUTER}.refresh_journey",
            side_effect=self.mock_refresh
        ):

            response = self.client.post(
                "/api/journeys/refresh",
                json={
                    "journey_id": created["journey_id"]
                }
            )

        self.assertEqual(
            response.headers.get("Cache-Control"),
            "no-store"
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)