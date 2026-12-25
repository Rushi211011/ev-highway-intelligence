from src.analytics.dynamic_queue import calculate_dynamic_queue

import json
import time
import requests
import numpy as np

from collections import Counter
from datetime import datetime, timezone, timedelta
from src.ingestion.dynamic_route import (
    calculate_route,
    select_location
)

from src.ingestion.dynamic_elevation import (
    calculate_dynamic_elevation,
    json_converter
)

from src.ingestion.dynamic_corridor_search import (
    discover_corridor_stations
)

from src.analytics.dynamic_energy import (
    calculate_dynamic_energy
)

from src.analytics.calculate_detours import (
    calculate_route as calculate_detour_route
)


MAX_DETOUR_REQUESTS = 5

# Provisional energy uncertainty allowance
ENERGY_MARGIN = 1.10


def classify_reachability(arrival_soc, reserve_soc):

    if arrival_soc <= 0:
        return "UNREACHABLE"

    if arrival_soc < reserve_soc:
        return "BELOW_RESERVE"

    return "WITHIN_RESERVE"


def calculate_dynamic_reachability(
    route,
    energy_result,
    stations,
    origin,
    destination
):

    summary = energy_result["summary"]

    profile = energy_result["battery_profile"]

    capacity = summary["battery_capacity_kwh"]

    starting_soc = summary["starting_soc_percent"]

    reserve_soc = summary["minimum_reserve_percent"]

    available_energy = capacity * starting_soc / 100

    total_distance = summary["route_distance_km"]

    energy_per_km = (
        summary["base_energy_kwh"]
        / total_distance
    )

    distances = [
        point["distance_km"]
        for point in profile
    ]

    cumulative_energy = [
        point["energy_consumed_kwh"]
        for point in profile
    ]

    reserve_breach = summary.get(
        "reserve_breach_distance_km"
    )

    depletion_distance = summary.get(
        "battery_depletion_distance_km"
    )

    results = []

    print("\nScreening charging stations...")

    # Stage 1: Initial geometric screening

    for station in stations:

        position = float(
            station["distance_along_route_km"]
        )

        off_route_distance = float(
            station["distance_from_route_km"]
        )

        if position < 0 or off_route_distance < 0:
            continue

        route_position = min(
            position,
            distances[-1]
        )

        route_energy = float(
            np.interp(
                route_position,
                distances,
                cumulative_energy
            )
        )

        # Straight-line distance is only an approximation.
        estimated_access_energy = (
            off_route_distance
            * energy_per_km
        )

        required_energy = (
            route_energy
            + estimated_access_energy
        ) * ENERGY_MARGIN

        arrival_soc = (
            available_energy - required_energy
        ) / capacity * 100

        status = classify_reachability(
            arrival_soc,
            reserve_soc
        )

        if (
            depletion_distance is not None
            and position >= depletion_distance
        ):
            status = "UNREACHABLE"

        elif (
            reserve_breach is not None
            and position >= reserve_breach
            and status == "WITHIN_RESERVE"
        ):
            status = "BELOW_RESERVE"

        record = {
            **station,

            "estimated_energy_to_station_kwh": round(
                required_energy, 3
            ),

            "estimated_arrival_soc_percent": round(
                max(0.0, arrival_soc), 2
            ),

            "reachability_status": status,

            "road_route_checked": False,

            "energy_method": "Geometric screening",

            "connector_compatibility": "NOT_VERIFIED",

            "distance_to_station_km": None,

            "time_to_station_minutes": None,

            "additional_distance_km": None,

            "additional_time_minutes": None
        }

        results.append(record)

    # Stage 2: Select candidates for road-based checks

    candidates = [
        station
        for station in results
        if station["reachability_status"]
        == "WITHIN_RESERVE"
    ]

    candidates.sort(
        key=lambda station: (
            not station.get(
                "availability_supported", False
            ),
            station["distance_from_route_km"],
            -station["distance_along_route_km"]
        )
    )

    selected = candidates[:MAX_DETOUR_REQUESTS]

    origin_coords = (
        float(origin["latitude"]),
        float(origin["longitude"])
    )

    destination_coords = (
        float(destination["latitude"]),
        float(destination["longitude"])
    )

    baseline_distance = float(
        route["distance_km"]
    )

    baseline_time = float(
        route["travel_time_minutes"]
    )

    successful_checks = 0
    failed_checks = 0
    rate_limited = False

    print("\nTotal stations screened:", len(results))

    print(
        "Selected for road-based checks:",
        len(selected)
    )

    for index, station in enumerate(
        selected, start=1
    ):

        print(
            f"\nChecking {index}/{len(selected)}:",
            station["station_name"]
        )

        charger_coords = (
            float(station["latitude"]),
            float(station["longitude"])
        )

        try:

            detour = calculate_detour_route(
                [origin_coords, charger_coords, destination_coords],
                route["departure_time"]
            )


            route_validation = validate_route(
                baseline=route,
                alternative=detour,
                origin=origin_coords,
                charger=charger_coords,
                destination=destination_coords
            )

            station["route_validation"] = route_validation

            station["route_validation_status"] = (
                route_validation["validation_status"]
            )

            print("\nROUTE VALIDATION:", station["station_name"])

            print(json.dumps(
                route_validation,
                indent=4,
                default=json_converter,
                allow_nan=False
            ))

            if route_validation["validation_status"] != (
                "STRUCTURAL_CHECKS_PASSED"
            ):
                station["road_route_checked"] = False

                raise ValueError(
                    "Route structural validation failed."
                )

            detour_summary = detour["summary"]

            legs = detour["legs"]

            if len(legs) != 2:
                raise ValueError(
                    "Unexpected number of route legs."
                )

            first_leg = legs[0]["summary"]
            second_leg = legs[1]["summary"]

            distance_to_station = (
                first_leg["lengthInMeters"] / 1000
            )

            time_to_station = (
                first_leg["travelTimeInSeconds"] / 60
            )

            remaining_distance = (
                second_leg["lengthInMeters"] / 1000
            )

            total_detour_distance = (
                detour_summary["lengthInMeters"]
                / 1000
            )

            total_detour_time = (
                detour_summary["travelTimeInSeconds"]
                / 60
            )

            additional_distance = (
                total_detour_distance
                - baseline_distance
            )

            additional_time = (
                total_detour_time - baseline_time
            )

            print("Baseline distance:", baseline_distance, "km")
            print("Detour distance:", total_detour_distance, "km")
            print("Baseline time:", baseline_time, "minutes")
            print("Detour time:", total_detour_time, "minutes")
            print("Baseline departure:", route["departure_time"])
            print("Detour departure:", detour_summary.get("departureTime"))
            print("Additional time:", round(additional_time, 2))

            # Estimate terrain-adjusted consumption
            # using the original journey's average.

            average_energy_per_km = (
                summary["total_energy_kwh"]
                / total_distance
            )

            estimated_energy = max(
                station[
                    "estimated_energy_to_station_kwh"
                ],
                distance_to_station
                * max(
                    energy_per_km,
                    average_energy_per_km
                )
                * ENERGY_MARGIN
            )

            arrival_soc = (
                available_energy - estimated_energy
            ) / capacity * 100

            status = classify_reachability(
                arrival_soc,
                reserve_soc
            )

            station.update({

                "road_route_checked": True,

                "distance_to_station_km": round(
                    distance_to_station, 3
                ),

                "time_to_station_minutes": round(
                    time_to_station, 2
                ),

                "remaining_distance_km": round(
                    remaining_distance, 3
                ),

                "total_route_distance_km": round(
                    total_detour_distance, 3
                ),

                "total_route_time_minutes": round(
                    total_detour_time, 2
                ),

                "additional_distance_km": round(
                    additional_distance, 3
                ),

                "additional_time_minutes": round(
                    additional_time, 2
                ),

                "estimated_energy_to_station_kwh": round(
                    estimated_energy, 3
                ),

                "estimated_arrival_soc_percent": round(
                    max(0.0, arrival_soc), 2
                ),

                "reachability_status": status,

                "energy_method": (
                    "Road distance with provisional "
                    "terrain-adjusted consumption"
                ),

                "road_route_collected_at": (
                    datetime.now(timezone.utc)
                    .isoformat()
                )
            })

            successful_checks += 1

            print(
                "Driving distance:",
                station["distance_to_station_km"],
                "km"
            )

            print(
                "Estimated arrival battery:",
                station["estimated_arrival_soc_percent"],
                "%"
            )

            print("Status:", status)

        except requests.HTTPError as error:

            failed_checks += 1

            status_code = error.response.status_code

            print("HTTP error:", status_code)

            if status_code == 429:
                rate_limited = True
                break

        except (
            requests.RequestException,
            ValueError,
            KeyError,
            TypeError
        ) as error:

            failed_checks += 1

            print(
                "Road check failed:",
                type(error).__name__
            )

        time.sleep(1)

    distribution = Counter(
        station["reachability_status"]
        for station in results
    )

    road_checked_candidates = [
        station
        for station in results
        if station["road_route_checked"]
        and station["reachability_status"]
        == "WITHIN_RESERVE"
    ]

    road_checked_candidates.sort(
        key=lambda station: (
            station["additional_time_minutes"]
        )
    )

    return {

        "summary": {

            "origin": origin["location_name"],

            "destination": destination["location_name"],

            "vehicle": summary["vehicle"],

            "route_distance_km": baseline_distance,

            "starting_soc_percent": starting_soc,

            "minimum_reserve_percent": reserve_soc,

            "total_stations_screened": len(results),

            "within_reserve": distribution.get(
                "WITHIN_RESERVE", 0
            ),

            "below_reserve": distribution.get(
                "BELOW_RESERVE", 0
            ),

            "unreachable": distribution.get(
                "UNREACHABLE", 0
            ),

            "road_checks_selected": len(selected),

            "successful_road_checks": successful_checks,

            "failed_road_checks": failed_checks,

            "unattempted_road_checks": (
                len(selected)
                - successful_checks
                - failed_checks
            ),

            "road_checked_within_reserve": len(
                road_checked_candidates
            ),

            "rate_limited": rate_limited,

            "energy_margin_percent": 10,

            "model_confidence": "PROVISIONAL",

            "collected_at": datetime.now(
                timezone.utc
            ).isoformat()
        },

        "stations": results,

        "road_checked_candidates": (
            road_checked_candidates
        )
    }


from src.analytics.dynamic_charging import calculate_dynamic_charging
from src.analytics.energy_consumption import load_vehicle_profiles

from src.recommendation.dynamic_ranking import rank_dynamic_stations

from src.analytics.route_validation import validate_route

def main():

    print("=" * 60)
    print("EV HIGHWAY INTELLIGENCE")
    print("DYNAMIC STATION REACHABILITY ENGINE")
    print("=" * 60)

    try:

        origin = select_location("departure")

        destination = select_location("destination")

        vehicle_key = input(
            "\nVehicle profile [standard_ev]: "
        ).strip().lower().replace(
            " ", "_"
        ) or "standard_ev"

        if vehicle_key not in (
            "compact_ev",
            "standard_ev",
            "long_range_ev"
        ):
            raise ValueError("Unknown vehicle profile.")

        current_soc = float(
            input("Current battery percentage: ")
        )

        if not 0 <= current_soc <= 100:
            raise ValueError(
                "Battery percentage must be 0 to 100."
            )

        print("\nGenerating dynamic route...")

        departure_time = (
            datetime.now(timezone.utc)
            + timedelta(minutes=15)
        ).isoformat(timespec="seconds")

        route = calculate_route(
            origin,
            destination,
            departure_time=departure_time
        )

        print("Common departure time:", departure_time)

        print("\nCollecting elevation data...")

        elevation = calculate_dynamic_elevation(
            route
        )

        print("\nCalculating energy consumption...")

        energy = calculate_dynamic_energy(
            elevation_result=elevation,
            vehicle_key=vehicle_key,
            current_soc=current_soc,
            traffic_delay_minutes=float(
                route.get(
                    "traffic_delay_minutes", 0
                ) or 0
            )
        )

        print("\nDiscovering charging stations...")

        corridor = discover_corridor_stations(
            route
        )

        result = calculate_dynamic_reachability(
            route=route,
            energy_result=energy,
            stations=corridor["stations"],
            origin=origin,
            destination=destination
        )

        print("\n" + "=" * 60)
        print("DYNAMIC REACHABILITY SUMMARY")
        print("=" * 60)

        print(json.dumps(
            result["summary"],
            indent=4,
            default=json_converter,
            allow_nan=False
        ))


        print("\nFetching targeted live availability...")

        queue_result = calculate_dynamic_queue(
            stations=result["road_checked_candidates"],
            compatible_connector_types=load_vehicle_profiles()[
                vehicle_key
            ]["compatible_connectors"]
        )


        result["road_checked_candidates"] = queue_result["stations"]

        updated_stations = {
            station["tomtom_station_id"]: station
            for station in queue_result["stations"]
        }

        result["stations"] = [
            updated_stations.get(
                station["tomtom_station_id"],
                station
            )
            for station in result.get("stations", [])
        ]

        print("\nDYNAMIC QUEUE SUMMARY")
        print("=" * 60)

        print(json.dumps(
            queue_result["summary"],
            indent=4,
            default=json_converter
        ))

        print("\nSTATION QUEUE RESULTS")
        print("=" * 60)

        for station in queue_result["stations"]:

            print(json.dumps({
                "station_id": station.get(
                    "tomtom_station_id"
                ),
                "station_name": station.get(
                    "station_name"
                ),
                "availability_id": station.get(
                    "availability_id"
                ),
                "availability_status": station.get(
                    "availability_status"
                ),
                "arrival_battery_percent": station.get(
                    "estimated_arrival_soc_percent"
                ),
                "estimated_wait_minutes": station.get(
                    "estimated_wait_minutes"
                ),
                "queue_status": station.get(
                    "queue_status"
                ),
                "queue_confidence": station.get(
                    "queue_confidence"
                ),
                "connector_queue_estimates": station.get(
                    "connector_queue_estimates"
                )
            }, indent=4, default=json_converter))


        print("\nCalculating dynamic charging requirements...")

        charging_result = calculate_dynamic_charging(
            stations=queue_result["stations"],
            energy_result=energy,
            vehicle_key=vehicle_key
        )

        result["road_checked_candidates"] = (
            charging_result["stations"]
        )

        updated_stations = {
            station["tomtom_station_id"]: station
            for station in charging_result["stations"]
        }

        if "stations" in result:
            result["stations"] = [
                updated_stations.get(
                    station["tomtom_station_id"],
                    station
                )
                for station in result["stations"]
            ]

        print("\nDYNAMIC CHARGING SUMMARY")
        print("=" * 60)

        print(json.dumps(
            charging_result["summary"],
            indent=4,
            default=json_converter,
            allow_nan=False
        ))

        print("\nSTATION CHARGING RESULTS")
        print("=" * 60)

        charging_fields = [
            "tomtom_station_id",
            "station_name",
            "distance_to_station_km",
            "remaining_distance_km",
            "estimated_arrival_soc_percent",
            "availability_status",
            "queue_status",
            "estimated_wait_minutes",
            "queue_confidence",
            "charging_connector_type",
            "charger_power_kw",
            "vehicle_max_power_kw",
            "effective_power_kw",
            "remaining_energy_required_kwh",
            "required_target_soc_percent",
            "target_soc_percent",
            "energy_required_kwh",
            "charging_time_minutes",
            "estimated_destination_soc_percent",
            "additional_stop_required",
            "total_route_time_minutes",
            "additional_time_minutes",
            "time_until_charging_completed",
            "snapshot_journey_time_minutes",
            "journey_time_difference_minutes",
            "charging_status",
            "model_confidence"
        ]

        for station in charging_result["stations"]:

            print(json.dumps(
                {
                    field: station.get(field)
                    for field in charging_fields
                },
                indent=4,
                default=json_converter,
                allow_nan=False
            ))


        print("\nRanking charging station candidates...")

        ranking_result = rank_dynamic_stations(
            stations=charging_result["stations"],
            vehicle_key=vehicle_key,
            near_tie_minutes=5,
            max_age_minutes=15
        )

        print("\nDYNAMIC RANKING SUMMARY")
        print("=" * 60)

        print(json.dumps(
            ranking_result["summary"],
            indent=4,
            default=json_converter,
            allow_nan=False
        ))

        print("\nRANKED CHARGING STATIONS")
        print("=" * 60)

        ranking_fields = [
            "rank",
            "tomtom_station_id",
            "station_name",
            "distance_to_station_km",
            "estimated_arrival_soc_percent",
            "target_soc_percent",
            "estimated_destination_soc_percent",
            "charger_power_kw",
            "effective_power_kw",
            "estimated_wait_minutes",
            "charging_time_minutes",
            "charging_stop_time_minutes",
            "snapshot_journey_time_minutes",
            "journey_time_difference_minutes",
            "effective_waiting_time_minutes",
            "observation_age_minutes",
            "ranking_status",
            "ranking_reason",
            "recommendation_confidence",
            "route_validation_status"
        ]

        for station in ranking_result["ranked_stations"]:

            print(json.dumps(
                {
                    field: station.get(field)
                    for field in ranking_fields
                },
                indent=4,
                default=json_converter,
                allow_nan=False
            ))

        print("\nUNRANKED CHARGING STATIONS")
        print("=" * 60)

        for station in ranking_result["unranked_stations"]:

            print(json.dumps({
                "station_id": station.get(
                    "tomtom_station_id"
                ),
                "station_name": station.get(
                    "station_name"
                ),
                "ranking_reason": station.get(
                    "ranking_reason"
                ),
                "estimated_arrival_soc_percent": station.get(
                    "estimated_arrival_soc_percent"
                ),
                "estimated_wait_minutes": station.get(
                    "estimated_wait_minutes"
                ),
                "charging_time_minutes": station.get(
                    "charging_time_minutes"
                )
            }, indent=4, default=json_converter))

        print("\nPREFERRED PROVISIONAL CANDIDATE")
        print("=" * 60)

        if ranking_result["ranked_stations"]:

            best = ranking_result["ranked_stations"][0]

            print("Station:", best["station_name"])

            print(
                "Arrival battery:",
                best["estimated_arrival_soc_percent"],
                "%"
            )

            print(
                "Target battery:",
                best["target_soc_percent"],
                "%"
            )

            print(
                "Charging duration:",
                best["charging_time_minutes"],
                "minutes"
            )

            print(
                "Snapshot journey time:",
                best["snapshot_journey_time_minutes"],
                "minutes"
            )

            print(
                "Confidence: PROVISIONAL"
            )

        else:

            print("No eligible single-stop candidate found.")

        print(
            "Future charger availability is not guaranteed."
        )

        print(
            "Alternative route validation remains pending."
        )

        print("\nROAD-CHECKED CANDIDATES")
        print("-" * 60)

        for station in result[
            "road_checked_candidates"
        ]:

            print(json.dumps({

                "station_name": station["station_name"],

                "distance_to_station_km": station[
                    "distance_to_station_km"
                ],

                "estimated_arrival_soc_percent": station[
                    "estimated_arrival_soc_percent"
                ],

                "additional_time_minutes": station[
                    "additional_time_minutes"
                ],

                "availability_status": station.get(
                    "availability_status"
                ),

                "reachability_status": station[
                    "reachability_status"
                ]

            }, indent=4, default=json_converter))

        print("\n" + "=" * 60)
        print("DYNAMIC REACHABILITY ANALYSIS COMPLETED")
        print("=" * 60)

    except (
        ValueError,
        RuntimeError,
        KeyError,
        TypeError
    ) as error:

        print("ERROR:", error)


if __name__ == "__main__":
    main()
