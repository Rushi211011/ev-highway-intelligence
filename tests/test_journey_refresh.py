import unittest

from copy import deepcopy
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

from app.backend.services.journey_refresh_service import (
    refresh_journey
)


SERVICE = "app.backend.services.journey_refresh_service"


def create_station(station_id, name, rank=None):

    return {
        "tomtom_station_id": station_id,
        "station_name": name,
        "rank": rank,
        "road_route_checked": True,
        "route_validation_status": "STRUCTURAL_CHECKS_PASSED",
        "estimated_wait_minutes": 0,
        "charging_time_minutes": 30,
        "estimated_arrival_soc_percent": 30,
        "estimated_destination_soc_percent": 15,
        "total_route_time_minutes": 220
    }


def create_journey():

    now = datetime.now(timezone.utc)

    chargezone = create_station(
        "station_1", "ChargeZone", 1
    )

    zeon = create_station(
        "station_2", "Zeon", 2
    )

    nikol = create_station(
        "station_3", "Nikol EV"
    )

    return {
        "status": "success",

        "journey_status": "CHARGING_STOP_RECOMMENDED",

        "request": {
            "vehicle_profile": "standard_ev",
            "starting_soc_percent": 65,
            "departure_time": (
                now + timedelta(minutes=15)
            ).isoformat()
        },

        "route": {
            "origin": "Pune",
            "destination": "Kolhapur",
            "distance_km": 255.3
        },

        "elevation": {
            "points": [
                {"elevation_m": 550}
            ]
        },

        "energy": {
            "summary": {
                "charging_required": True,
                "total_energy_kwh": 43.43
            }
        },

        "stations": [
            chargezone,
            zeon,
            nikol
        ],

        "ranked_stations": [
            chargezone,
            zeon
        ],

        "unranked_stations": [
            nikol
        ],

        "preferred_station": chargezone,

        "metadata": {
            "limitations": []
        }
    }


def mock_queue(
    stations,
    compatible_connector_types=None
):

    updated = deepcopy(stations)

    simulated_waits = {
        "station_1": 25,
        "station_2": 0,
        "station_3": 10
    }

    for station in updated:

        station["estimated_wait_minutes"] = (
            simulated_waits[
                station["tomtom_station_id"]
            ]
        )

    return {
        "stations": updated,

        "summary": {
            "successful_availability_requests": len(updated),
            "rate_limited": False
        }
    }


def mock_charging(
    stations,
    energy_result,
    vehicle_key="standard_ev"
):

    updated = deepcopy(stations)

    for station in updated:

        station["snapshot_journey_time_minutes"] = (
            station["total_route_time_minutes"]
            + station["charging_time_minutes"]
            + station["estimated_wait_minutes"]
        )

    return {
        "stations": updated,
        "summary": {
            "stations_processed": len(updated)
        }
    }


def mock_ranking(
    stations,
    vehicle_key="standard_ev",
    near_tie_minutes=5,
    max_age_minutes=15
):

    ranked = sorted(
        deepcopy(stations),
        key=lambda station:
            station["snapshot_journey_time_minutes"]
    )

    for index, station in enumerate(
        ranked, start=1
    ):

        station["rank"] = index

    return {
        "ranked_stations": ranked,
        "unranked_stations": [],
        "summary": {
            "ranked_stations": len(ranked)
        }
    }


class TestJourneyRefresh(unittest.TestCase):

    def setUp(self):

        self.journey = create_journey()

        self.queue_patch = patch(
            f"{SERVICE}.calculate_dynamic_queue",
            side_effect=mock_queue
        )

        self.charging_patch = patch(
            f"{SERVICE}.calculate_dynamic_charging",
            side_effect=mock_charging
        )

        self.ranking_patch = patch(
            f"{SERVICE}.rank_dynamic_stations",
            side_effect=mock_ranking
        )

        self.queue = self.queue_patch.start()
        self.charging = self.charging_patch.start()
        self.ranking = self.ranking_patch.start()

        self.addCleanup(self.queue_patch.stop)
        self.addCleanup(self.charging_patch.stop)
        self.addCleanup(self.ranking_patch.stop)

    def test_recommendation_changes(self):

        result = refresh_journey(self.journey)

        self.assertEqual(
            result["preferred_station"]["station_name"],
            "Zeon"
        )

        self.assertTrue(
            result["refresh"]["recommendation_changed"]
        )

        self.assertEqual(
            result["refresh"]["change_type"],
            "STATION_CHANGED"
        )

    def test_unranked_station_reconsidered(self):

        result = refresh_journey(self.journey)

        self.assertEqual(
            result["refresh"]["stations_refreshed"],
            3
        )

        ranked_ids = [
            station["tomtom_station_id"]
            for station in result["ranked_stations"]
        ]

        self.assertIn("station_3", ranked_ids)

    def test_original_journey_preserved(self):

        original = deepcopy(self.journey)

        refresh_journey(self.journey)

        self.assertEqual(
            self.journey,
            original
        )

    def test_route_preserved(self):

        result = refresh_journey(self.journey)

        self.assertEqual(
            result["route"],
            self.journey["route"]
        )

        self.assertFalse(
            result["refresh"]["route_recalculated"]
        )

    def test_elevation_preserved(self):

        result = refresh_journey(self.journey)

        self.assertEqual(
            result["elevation"],
            self.journey["elevation"]
        )

    def test_energy_preserved(self):

        result = refresh_journey(self.journey)

        self.assertEqual(
            result["energy"],
            self.journey["energy"]
        )

    def test_expired_journey_rejected(self):

        self.journey["request"]["departure_time"] = (
            datetime.now(timezone.utc)
            - timedelta(minutes=1)
        ).isoformat()

        with self.assertRaises(ValueError):

            refresh_journey(self.journey)

        self.queue.assert_not_called()

    def test_invalid_route_excluded(self):

        self.journey["ranked_stations"][0][
            "route_validation_status"
        ] = "VALIDATION_FAILED"

        result = refresh_journey(self.journey)

        self.assertEqual(
            result["refresh"]["stations_refreshed"],
            2
        )

    def test_recommendation_lost(self):

        self.ranking.side_effect = None

        self.ranking.return_value = {
            "ranked_stations": [],
            "unranked_stations": deepcopy(
                self.journey["stations"]
            ),
            "summary": {
                "ranked_stations": 0
            }
        }

        result = refresh_journey(self.journey)

        self.assertIsNone(
            result["preferred_station"]
        )

        self.assertEqual(
            result["refresh"]["change_type"],
            "RECOMMENDATION_LOST"
        )

    def test_charging_not_required(self):

        self.journey["energy"]["summary"][
            "charging_required"
        ] = False

        result = refresh_journey(self.journey)

        self.assertIsNone(
            result["preferred_station"]
        )

        self.assertEqual(
            result["journey_status"],
            "DIRECT_JOURNEY_ESTIMATED_FEASIBLE"
        )

    def test_refresh_timestamp(self):

        result = refresh_journey(self.journey)

        self.assertIn(
            "refreshed_at",
            result["refresh"]
        )

        self.assertEqual(
            result["refresh"]["refreshed_at"],
            result["metadata"]["last_refreshed_at"]
        )

    def test_rate_limit_reported(self):

        def limited_queue(
            stations,
            compatible_connector_types=None
        ):

            result = mock_queue(
                stations,
                compatible_connector_types
            )

            result["summary"]["rate_limited"] = True

            return result

        self.queue.side_effect = limited_queue

        result = refresh_journey(self.journey)

        self.assertTrue(
            result["refresh"]["rate_limited"]
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)