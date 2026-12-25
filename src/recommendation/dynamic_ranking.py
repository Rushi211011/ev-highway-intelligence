from src.analytics.dynamic_waiting import calculate_dynamic_waiting


import json
import math

from datetime import datetime, timezone
from collections import Counter

from src.analytics.energy_consumption import (
    load_vehicle_profiles
)


MAX_OBSERVATION_AGE_MINUTES = 15
NEAR_TIE_MINUTES = 5


def valid_number(value):

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def observation_age_minutes(timestamp, now):

    if not timestamp:
        return None

    try:

        observed = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        if observed.tzinfo is None:
            return None

        age = (
            now - observed
        ).total_seconds() / 60

        return age if age >= 0 else None

    except (ValueError, TypeError, AttributeError):

        return None


def evaluate_candidate(
    station,
    vehicle,
    now,
    max_age_minutes
):

    result = dict(station)

    result.update({
        "rank": None,
        "ranking_status": "UNRANKED",
        "ranking_reason": None,
        "observation_age_minutes": None,
        "charging_stop_time_minutes": None,
        "effective_waiting_time_minutes": None,
        "recommendation_confidence": "PROVISIONAL",
        "route_validation_status": station.get(
            "route_validation_status", "PENDING"
        )
    })

    def reject(reason):

        result["ranking_reason"] = reason

        return result

    if station.get("route_validation_status") == "VALIDATION_FAILED":

        return reject("Route structural validation failed")

    if not station.get("road_route_checked"):

        return reject("Road reachability not checked")

    if station.get("reachability_status") != "WITHIN_RESERVE":

        return reject("Insufficient arrival battery reserve")

    arrival = station.get(
        "estimated_arrival_soc_percent"
    )

    destination = station.get(
        "estimated_destination_soc_percent"
    )

    reserve = vehicle["minimum_soc_percent"]

    if (
        not valid_number(arrival)
        or not reserve <= arrival <= 100
    ):

        return reject("Invalid or insufficient arrival battery")

    if station.get("additional_stop_required") is not False:

        return reject("Single-stop journey not established")

    if (
        not valid_number(destination)
        or not reserve <= destination <= 100
    ):

        return reject("Insufficient destination battery reserve")

    charging_time = station.get(
        "charging_time_minutes"
    )

    if (
        not valid_number(charging_time)
        or charging_time < 0
    ):

        return reject("Charging duration unavailable")

    if charging_time == 0:

        return reject("Charging stop not required")

    connector = station.get(
        "charging_connector_type"
    )

    if connector not in vehicle["compatible_connectors"]:

        return reject("Connector compatibility not established")

    if station.get("availability_status") != "Status received":

        return reject("Live availability unavailable")

    timestamp = (
        station.get("queue_observed_at")
        or station.get("availability_collected_at")
    )

    age = observation_age_minutes(
        timestamp,
        now
    )

    if age is None:

        return reject("Invalid availability timestamp")

    result["observation_age_minutes"] = round(
        age, 2
    )

    if age > max_age_minutes:

        return reject("Stale availability observation")

    queue_wait = station.get(
        "estimated_wait_minutes"
    )

    if (
        not valid_number(queue_wait)
        or queue_wait < 0
    ):

        return reject("Unknown queue duration")

    drive_time = station.get(
        "total_route_time_minutes"
    )

    if (
        not valid_number(drive_time)
        or drive_time <= 0
    ):

        return reject("Invalid journey driving time")

    # Calculate dynamic waiting and journey metrics.

    waiting = calculate_dynamic_waiting(station)

    result.update(waiting)

    result["charging_stop_time_minutes"] = waiting[
        "charging_stop_overhead_minutes"
    ]

    result["ranking_status"] = "PROVISIONALLY_ELIGIBLE"

    result["ranking_reason"] = (
        "Reachable, compatible and recent queue observation"
    )

    return result


def rank_dynamic_stations(
    stations,
    vehicle_key="standard_ev",
    near_tie_minutes=NEAR_TIE_MINUTES,
    max_age_minutes=MAX_OBSERVATION_AGE_MINUTES,
    now=None
):

    if (
        not valid_number(near_tie_minutes)
        or near_tie_minutes < 0
    ):

        raise ValueError("Invalid near-tie threshold.")

    if (
        not valid_number(max_age_minutes)
        or max_age_minutes <= 0
    ):

        raise ValueError("Invalid observation age threshold.")

    profiles = load_vehicle_profiles()

    if vehicle_key not in profiles:

        raise ValueError("Unknown vehicle profile.")

    vehicle = profiles[vehicle_key]

    now = now or datetime.now(timezone.utc)

    evaluated = [

        evaluate_candidate(
            station,
            vehicle,
            now,
            max_age_minutes
        )

        for station in stations
    ]

    eligible = [

        station for station in evaluated

        if station["ranking_status"]
        == "PROVISIONALLY_ELIGIBLE"
    ]

    unranked = [

        station for station in evaluated

        if station["ranking_status"]
        == "UNRANKED"
    ]

    eligible.sort(
        key=lambda station: (
            station["snapshot_journey_time_minutes"],
            str(station.get("tomtom_station_id", ""))
        )
    )

    ranked = []

    # Group approximately equal journey times.
    # Prefer higher arrival battery within each group.

    while eligible:

        fastest_time = eligible[0][
            "snapshot_journey_time_minutes"
        ]

        group = [

            station for station in eligible

            if station["snapshot_journey_time_minutes"]
            <= fastest_time + near_tie_minutes
        ]

        eligible = [

            station for station in eligible

            if station["snapshot_journey_time_minutes"]
            > fastest_time + near_tie_minutes
        ]

        group.sort(
            key=lambda station: (
                -station["estimated_arrival_soc_percent"],
                -station["estimated_destination_soc_percent"],
                station["snapshot_journey_time_minutes"],
                str(station.get("tomtom_station_id", ""))
            )
        )

        ranked.extend(group)

    for index, station in enumerate(ranked, start=1):

        station["rank"] = index

        station["ranking_status"] = (
            "PROVISIONALLY_RANKED"
        )

    preferred = ranked[0] if ranked else None

    fastest = min(
        ranked,
        key=lambda station: station[
            "snapshot_journey_time_minutes"
        ],
        default=None
    )

    reasons = Counter(
        station["ranking_reason"]
        for station in unranked
    )

    return {

        "summary": {

            "vehicle": vehicle["vehicle_name"],

            "vehicle_profile": vehicle_key,

            "stations_evaluated": len(evaluated),

            "ranked_stations": len(ranked),

            "unranked_stations": len(unranked),

            "preferred_station": (
                preferred["station_name"]
                if preferred else None
            ),

            "preferred_station_id": (
                preferred.get("tomtom_station_id")
                if preferred else None
            ),

            "fastest_station": (
                fastest["station_name"]
                if fastest else None
            ),

            "fastest_snapshot_journey_minutes": (
                fastest["snapshot_journey_time_minutes"]
                if fastest else None
            ),

            "near_tie_threshold_minutes": near_tie_minutes,

            "max_observation_age_minutes": max_age_minutes,

            "unranked_reasons": dict(reasons),

            "recommendation_confidence": "PROVISIONAL",

            "route_validation_status": (
                "NO_RANKED_STATIONS"
                if not ranked
                else "STRUCTURAL_CHECKS_PASSED"
                if all(
                    station["route_validation_status"]
                    == "STRUCTURAL_CHECKS_PASSED"
                    for station in ranked
                )
                else "PENDING_OR_INCOMPLETE"
            ),

            "arrival_queue_prediction_available": False,

            "generated_at": now.isoformat()
        },

        "ranked_stations": ranked,

        "unranked_stations": unranked
    }


def run_ranking_tests():

    now = datetime.now(timezone.utc)

    sample = {

        "tomtom_station_id": "test-1",

        "station_name": "ChargeZone Test",

        "road_route_checked": True,

        "reachability_status": "WITHIN_RESERVE",

        "estimated_arrival_soc_percent": 31.54,

        "estimated_destination_soc_percent": 10.57,

        "additional_stop_required": False,

        "charging_connector_type": "IEC62196Type2CCS",

        "availability_status": "Status received",

        "availability_collected_at": now.isoformat(),

        "estimated_wait_minutes": 0,

        "charging_time_minutes": 33.35,

        "total_route_time_minutes": 217.47,

        "additional_time_minutes": -46.06
    }

    nikol = {

        **sample,

        "tomtom_station_id": "test-2",

        "station_name": "Nikol Test",

        "estimated_arrival_soc_percent": 26.97,

        "estimated_destination_soc_percent": 10.10,

        "charging_time_minutes": 32.27,

        "total_route_time_minutes": 217.90
    }

    print("=" * 60)
    print("DYNAMIC RANKING ENGINE TESTS")
    print("=" * 60)

    # Test 1: Near-tie battery preference.

    result = rank_dynamic_stations(
        [sample, nikol],
        now=now
    )

    assert result["summary"]["preferred_station"] == (
        "ChargeZone Test"
    )

    assert result["summary"]["fastest_station"] == (
        "Nikol Test"
    )

    print("[PASS] Near-tie battery safety preference")

    # Test 2: Queue increase changes ranking.

    busy = {
        **sample,
        "estimated_wait_minutes": 20
    }

    result = rank_dynamic_stations(
        [busy, nikol],
        now=now
    )

    assert result["summary"]["preferred_station"] == (
        "Nikol Test"
    )

    print("[PASS] Dynamic queue re-ranking")

    # Test 3: Unknown queue.

    unknown = {
        **sample,
        "estimated_wait_minutes": None
    }

    result = rank_dynamic_stations(
        [unknown],
        now=now
    )

    assert result["summary"]["ranked_stations"] == 0

    assert result["summary"]["unranked_stations"] == 1

    print("[PASS] Unknown queue handling")

    # Test 4: Insufficient battery reserve.

    low_battery = {
        **sample,
        "estimated_arrival_soc_percent": 5
    }

    result = rank_dynamic_stations(
        [low_battery],
        now=now
    )

    assert result["summary"]["ranked_stations"] == 0

    print("[PASS] Battery reserve protection")

    # Test 5: Stale availability.

    stale = {
        **sample,
        "availability_collected_at":
            "2020-01-01T00:00:00+00:00"
    }

    result = rank_dynamic_stations(
        [stale],
        now=now
    )

    assert result["summary"]["ranked_stations"] == 0

    print("[PASS] Stale availability protection")

    # Test 6: Incompatible connector.

    incompatible = {
        **sample,
        "charging_connector_type":
            "IEC62196Type2Outlet"
    }

    result = rank_dynamic_stations(
        [incompatible],
        now=now
    )

    assert result["summary"]["ranked_stations"] == 0

    print("[PASS] Connector compatibility")

    # Test 7: Additional stop required.

    multi_stop = {
        **sample,
        "additional_stop_required": True
    }

    result = rank_dynamic_stations(
        [multi_stop],
        now=now
    )

    assert result["summary"]["ranked_stations"] == 0

    print("[PASS] Single-stop feasibility protection")

    # Test 8: No available candidates.

    result = rank_dynamic_stations(
        [],
        now=now
    )

    assert result["summary"]["preferred_station"] is None

    print("[PASS] Empty candidate handling")

    # Test 9: Signed journey difference.

    result = rank_dynamic_stations(
        [sample],
        now=now
    )

    station = result["ranked_stations"][0]

    assert station["journey_time_difference_minutes"] == -12.71

    assert station["effective_waiting_time_minutes"] is None

    print("[PASS] Unvalidated detour savings protection")

    # Test 10: Destination reserve.

    low_destination = {
        **sample,
        "estimated_destination_soc_percent": 5
    }

    result = rank_dynamic_stations(
        [low_destination],
        now=now
    )

    assert result["summary"]["ranked_stations"] == 0

    print("[PASS] Destination reserve protection")

    print("\nAll 10 dynamic ranking tests passed.")
    print("No API requests made.")
    print("No database records modified.")


if __name__ == "__main__":

    run_ranking_tests()
