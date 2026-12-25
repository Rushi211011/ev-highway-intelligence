import json

from copy import deepcopy
from datetime import datetime, timezone

from src.ingestion.dynamic_elevation import (
    json_converter
)

from src.analytics.energy_consumption import (
    load_vehicle_profiles
)

from src.analytics.dynamic_queue import (
    calculate_dynamic_queue
)

from src.analytics.dynamic_charging import (
    calculate_dynamic_charging
)

from src.recommendation.dynamic_ranking import (
    rank_dynamic_stations
)


def refresh_journey(journey):

    started_at = datetime.now(timezone.utc)

    result = deepcopy(journey)

    vehicle_key = result["request"]["vehicle_profile"]

    profiles = load_vehicle_profiles()

    if vehicle_key not in profiles:
        raise ValueError("Unknown vehicle profile.")

    vehicle = profiles[vehicle_key]

    departure_time = datetime.fromisoformat(
        result["request"]["departure_time"]
    )

    if departure_time.tzinfo is None:
        raise ValueError("Invalid departure timestamp.")

    if started_at >= departure_time:
        raise ValueError(
            "Journey departure has passed. "
            "Generate a new journey plan."
        )

    previous_preferred = result.get(
        "preferred_station"
    )

    previous_id = (
        previous_preferred.get("tomtom_station_id")
        if previous_preferred
        else None
    )

    previous_name = (
        previous_preferred.get("station_name")
        if previous_preferred
        else None
    )

    # Include ranked and previously unranked candidates.

    candidates = {}

    for station in (
        result.get("ranked_stations", [])
        + result.get("unranked_stations", [])
    ):

        if (
            station.get("road_route_checked")
            and station.get("route_validation_status")
            == "STRUCTURAL_CHECKS_PASSED"
        ):

            station_id = station["tomtom_station_id"]

            candidates[station_id] = station

    candidates = list(candidates.values())

    print("\nDYNAMIC JOURNEY REFRESH")
    print("=" * 60)
    print("Candidates:", len(candidates))

    # STEP 1: Refresh charger availability.

    print("\n[1/3] Refreshing charger availability...")

    queue = calculate_dynamic_queue(
        stations=candidates,
        compatible_connector_types=vehicle[
            "compatible_connectors"
        ]
    )

    # STEP 2: Recalculate charging duration.

    print("\n[2/3] Updating charging calculations...")

    charging = calculate_dynamic_charging(
        stations=queue["stations"],
        energy_result=result["energy"],
        vehicle_key=vehicle_key
    )

    # STEP 3: Re-rank charging stations.

    print("\n[3/3] Updating station rankings...")

    ranking = rank_dynamic_stations(
        stations=charging["stations"],
        vehicle_key=vehicle_key,
        near_tie_minutes=5,
        max_age_minutes=15
    )

    ranked = ranking["ranked_stations"]

    unranked = ranking["unranked_stations"]

    charging_required = result["energy"]["summary"][
        "charging_required"
    ]

    preferred = (
        ranked[0]
        if ranked and charging_required
        else None
    )

    current_id = (
        preferred.get("tomtom_station_id")
        if preferred
        else None
    )

    current_name = (
        preferred.get("station_name")
        if preferred
        else None
    )

    recommendation_changed = (
        previous_id != current_id
    )

    # Determine recommendation change.

    if not charging_required:

        change_type = "CHARGING_NOT_REQUIRED"

        message = (
            "Intermediate charging is not required "
            "according to the existing energy model."
        )

    elif previous_id and not current_id:

        change_type = "RECOMMENDATION_LOST"

        message = (
            "No eligible charging station could "
            "be confirmed after refreshing."
        )

    elif not previous_id and current_id:

        change_type = "RECOMMENDATION_AVAILABLE"

        message = (
            f"{current_name} is now the preferred "
            "provisional charging station."
        )

    elif previous_id != current_id:

        change_type = "STATION_CHANGED"

        message = (
            f"Preferred charging station changed "
            f"from {previous_name} to {current_name}."
        )

    elif current_id:

        change_type = "STATION_UNCHANGED"

        message = (
            f"{current_name} remains the preferred "
            "provisional charging station."
        )

    else:

        change_type = "NO_RECOMMENDATION"

        message = (
            "No eligible single-stop recommendation "
            "is currently available."
        )

    # Synchronize station records.

    updated_stations = {
        station["tomtom_station_id"]: station
        for station in charging["stations"]
    }

    for station in ranked + unranked:

        station_id = station["tomtom_station_id"]

        updated_stations[station_id] = {
            **updated_stations.get(station_id, {}),
            **station
        }

    result["stations"] = [

        updated_stations.get(
            station["tomtom_station_id"],
            station
        )

        for station in result["stations"]
    ]

    # Update journey status.

    if not charging_required:

        result["journey_status"] = (
            "DIRECT_JOURNEY_ESTIMATED_FEASIBLE"
        )

    elif preferred:

        result["journey_status"] = (
            "CHARGING_STOP_RECOMMENDED"
        )

    else:

        result["journey_status"] = (
            "NO_ELIGIBLE_SINGLE_STOP_FOUND"
        )

    # Update dynamic results.

    result["queue"] = queue["summary"]

    result["charging"] = charging["summary"]

    result["ranking"] = ranking["summary"]

    result["ranked_stations"] = ranked

    result["unranked_stations"] = unranked

    result["preferred_station"] = preferred

    completed_at = datetime.now(timezone.utc)

    processing_time = (
        completed_at - started_at
    ).total_seconds()

    result["refresh"] = {

        "refreshed_at": completed_at.isoformat(),

        "processing_time_seconds": round(
            processing_time, 2
        ),

        "previous_station_id": previous_id,

        "previous_station_name": previous_name,

        "current_station_id": current_id,

        "current_station_name": current_name,

        "recommendation_changed": (
            recommendation_changed
        ),

        "change_type": change_type,

        "message": message,

        "stations_refreshed": len(candidates),

        "successful_availability_requests": (
            queue["summary"][
                "successful_availability_requests"
            ]
        ),

        "rate_limited": queue["summary"][
            "rate_limited"
        ],

        "route_recalculated": False,

        "elevation_recalculated": False,

        "energy_recalculated": False,

        "traffic_refreshed": False,

        "arrival_queue_prediction_available": False,

        "model_confidence": "PROVISIONAL"
    }

    result["metadata"]["last_refreshed_at"] = (
        completed_at.isoformat()
    )

    result["metadata"]["limitations"] = list(
        dict.fromkeys(
            result["metadata"].get("limitations", [])
            + [
                "Refresh reuses the original route, "
                "traffic and battery assumptions.",

                "Only previously evaluated charging "
                "stations are reconsidered.",

                "Refresh is intended for "
                "pre-departure planning."
            ]
        )
    )

    print("\nREFRESH COMPLETED")
    print("=" * 60)

    print("Previous station:", previous_name)
    print("Current station:", current_name)
    print("Recommendation changed:", recommendation_changed)
    print("Processing time:", round(processing_time, 2))

    return json.loads(
        json.dumps(
            result,
            default=json_converter,
            allow_nan=False
        )
    )