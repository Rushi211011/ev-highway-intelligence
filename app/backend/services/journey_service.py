
import json
import math

from datetime import datetime, timezone, timedelta

from src.ingestion.dynamic_route import calculate_route

from src.ingestion.dynamic_elevation import (
    calculate_dynamic_elevation,
    json_converter
)

from src.ingestion.dynamic_corridor_search import (
    discover_corridor_stations
)

from src.analytics.energy_consumption import (
    load_vehicle_profiles
)

from src.analytics.dynamic_energy import (
    calculate_dynamic_energy
)

from src.analytics.dynamic_reachability import (
    calculate_dynamic_reachability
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


def plan_journey(
    origin,
    destination,
    vehicle_key="standard_ev",
    current_soc=65
):

    started_at = datetime.now(timezone.utc)

    profiles = load_vehicle_profiles()

    if vehicle_key not in profiles:
        raise ValueError("Unknown vehicle profile.")

    if not math.isfinite(current_soc) or not 0 <= current_soc <= 100:
        raise ValueError("Battery percentage must be between 0 and 100.")

    vehicle = profiles[vehicle_key]

    if (
        origin["latitude"] == destination["latitude"]
        and origin["longitude"] == destination["longitude"]
    ):
        raise ValueError("Origin and destination must be different.")

    departure_time = (
        datetime.now(timezone.utc)
        + timedelta(minutes=15)
    ).isoformat(timespec="seconds")

    # STEP 1: Dynamic routing.

    print("\n[1/8] Generating dynamic route...")

    route = calculate_route(
        origin,
        destination,
        departure_time=departure_time
    )

    # STEP 2: Elevation analysis.

    print("\n[2/8] Collecting elevation data...")

    elevation = calculate_dynamic_elevation(
        route
    )

    # STEP 3: Battery consumption.

    print("\n[3/8] Calculating battery consumption...")

    energy = calculate_dynamic_energy(
        elevation_result=elevation,
        vehicle_key=vehicle_key,
        current_soc=current_soc,
        traffic_delay_minutes=float(
            route.get("traffic_delay_minutes", 0) or 0
        )
    )

    # STEP 4: Charging station discovery.

    print("\n[4/8] Discovering charging stations...")

    corridor = discover_corridor_stations(
        route
    )

    # STEP 5: Reachability and route validation.

    print("\n[5/8] Validating reachable charging stations...")

    reachability = calculate_dynamic_reachability(
        route=route,
        energy_result=energy,
        stations=corridor["stations"],
        origin=origin,
        destination=destination
    )

    candidates = reachability[
        "road_checked_candidates"
    ]

    # STEP 6: Targeted live availability.

    print("\n[6/8] Calculating queue estimates...")

    queue = calculate_dynamic_queue(
        stations=candidates,
        compatible_connector_types=vehicle[
            "compatible_connectors"
        ]
    )

    # STEP 7: Charging duration.

    print("\n[7/8] Calculating charging duration...")

    charging = calculate_dynamic_charging(
        stations=queue["stations"],
        energy_result=energy,
        vehicle_key=vehicle_key
    )

    # STEP 8: Waiting time and ranking.

    print("\n[8/8] Ranking charging stations...")

    ranking = rank_dynamic_stations(
        stations=charging["stations"],
        vehicle_key=vehicle_key,
        near_tie_minutes=5,
        max_age_minutes=15
    )

    ranked_stations = ranking["ranked_stations"]

    unranked_stations = ranking["unranked_stations"]

    charging_required = energy["summary"][
        "charging_required"
    ]

    preferred = (
        ranked_stations[0]
        if ranked_stations and charging_required
        else None
    )

    # Determine overall journey status.

    if not charging_required:

        journey_status = "DIRECT_JOURNEY_ESTIMATED_FEASIBLE"

    elif preferred:

        journey_status = "CHARGING_STOP_RECOMMENDED"

    else:

        journey_status = "NO_ELIGIBLE_SINGLE_STOP_FOUND"

    # Synchronize updated station records.

    updated_stations = {
        station["tomtom_station_id"]: station
        for station in charging["stations"]
    }

    for station in ranked_stations + unranked_stations:

        station_id = station["tomtom_station_id"]

        updated_stations[station_id] = {
            **updated_stations.get(station_id, {}),
            **station
        }

    all_stations = [

        updated_stations.get(
            station["tomtom_station_id"],
            station
        )

        for station in reachability["stations"]
    ]

    completed_at = datetime.now(timezone.utc)

    processing_time = (
        completed_at - started_at
    ).total_seconds()

    result = {

        "status": "success",

        "journey_status": journey_status,

        "request": {
            "origin": origin,
            "destination": destination,
            "vehicle_profile": vehicle_key,
            "vehicle_name": vehicle["vehicle_name"],
            "starting_soc_percent": current_soc,
            "departure_time": departure_time
        },

        "route": route,

        "elevation": elevation,

        "energy": energy,

        "station_discovery": {
            key: value
            for key, value in corridor.items()
            if key != "stations"
        },

        "reachability": reachability["summary"],

        "queue": queue["summary"],

        "charging": charging["summary"],

        "ranking": ranking["summary"],

        "stations": all_stations,

        "ranked_stations": ranked_stations,

        "unranked_stations": unranked_stations,

        "preferred_station": preferred,

        "metadata": {

            "started_at": started_at.isoformat(),

            "completed_at": completed_at.isoformat(),

            "processing_time_seconds": round(
                processing_time, 2
            ),

            "model_confidence": "PROVISIONAL",

            "arrival_queue_prediction_available": False,

            "database_records_modified": False,

            "limitations": [

                "Charger availability is a snapshot.",

                "Future queue duration is not guaranteed.",

                "Vehicle profiles are generic estimates.",

                "Alternative route energy is provisional.",

                "Structural validation does not prove "
                "route optimality.",

                "Unverified route savings are excluded "
                "from effective waiting time.",

                "Multi-stop journey planning is not "
                "currently supported."
            ]
        }
    }

    # Convert NumPy values and enforce valid JSON.

    result = json.loads(
        json.dumps(
            result,
            default=json_converter,
            allow_nan=False
        )
    )

    print("\nJourney planning completed.")

    print(
        "Processing time:",
        round(processing_time, 2),
        "seconds"
    )

    return result
