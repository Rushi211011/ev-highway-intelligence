
import json
import math

from collections import Counter

from src.analytics.energy_consumption import (
    load_vehicle_profiles
)

from src.analytics.effective_waiting_time import (
    calculate_charging_time
)


ENERGY_MARGIN = 1.10
CHARGING_EFFICIENCY = 0.90
TAPER_FACTOR = 0.80


def valid_number(value):

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def find_compatible_charger_power(
    station,
    vehicle
):

    compatible_types = vehicle[
        "compatible_connectors"
    ]

    selected_type = station.get(
        "queue_connector_type"
    )

    connectors = station.get(
        "connectors"
    ) or []

    powers = []

    for connector in connectors:

        connector_type = (
            connector.get("connectorType")
            or connector.get("connector_type")
            or connector.get("type")
        )

        if connector_type not in compatible_types:
            continue

        if selected_type and connector_type != selected_type:
            continue

        power = connector.get("ratedPowerKW")

        if valid_number(power) and power > 0:

            powers.append({
                "connector_type": connector_type,
                "rated_power_kw": float(power)
            })

    if not powers:
        return None

    # Conservative choice when matching connectors
    # have different reported power ratings.

    return min(
        powers,
        key=lambda item: item["rated_power_kw"]
    )


def calculate_station_charging(
    station,
    vehicle,
    average_energy_per_km
):

    result = dict(station)

    result.update({

        "charging_status": "UNKNOWN",

        "remaining_energy_required_kwh": None,

        "required_target_soc_percent": None,

        "target_soc_percent": None,

        "energy_required_kwh": None,

        "charger_power_kw": None,

        "vehicle_max_power_kw": vehicle[
            "max_charging_power_kw"
        ],

        "effective_power_kw": None,

        "charging_time_minutes": None,

        "additional_stop_required": None,

        "estimated_destination_soc_percent": None,

        "snapshot_journey_time_minutes": None,

        "journey_time_difference_minutes": None,

        "time_until_charging_completed": None,

        "model_confidence": "PROVISIONAL"
    })

    if (
        station.get("reachability_status")
        != "WITHIN_RESERVE"
        or not station.get("road_route_checked")
    ):

        result["charging_status"] = (
            "REACHABILITY_NOT_CONFIRMED"
        )

        return result

    capacity = vehicle["battery_capacity_kwh"]

    reserve_soc = vehicle["minimum_soc_percent"]

    arrival_soc = station.get(
        "estimated_arrival_soc_percent"
    )

    remaining_distance = station.get(
        "remaining_distance_km"
    )

    if (
        not valid_number(arrival_soc)
        or not valid_number(remaining_distance)
        or not 0 <= arrival_soc <= 100
        or remaining_distance < 0
    ):

        result["charging_status"] = (
            "MISSING_JOURNEY_DATA"
        )

        return result

    # Estimate remaining energy using the greater
    # of base consumption and original route average.

    consumption = max(
        vehicle["base_consumption_kwh_per_km"],
        average_energy_per_km
    )

    remaining_energy = (
        remaining_distance
        * consumption
        * ENERGY_MARGIN
    )

    reserve_energy = (
        capacity * reserve_soc / 100
    )

    required_energy = (
        remaining_energy + reserve_energy
    )

    required_soc = (
        required_energy / capacity * 100
    )

    result["remaining_energy_required_kwh"] = round(
        remaining_energy, 3
    )

    result["required_target_soc_percent"] = round(
        required_soc, 2
    )

    if required_soc > 100:

        result["additional_stop_required"] = True

        result["charging_status"] = (
            "ADDITIONAL_STOP_REQUIRED"
        )

        return result

    result["additional_stop_required"] = False

    # Round target upward to the next whole percent.

    target_soc = max(
        arrival_soc,
        math.ceil(required_soc)
    )

    result["target_soc_percent"] = target_soc

    result["energy_required_kwh"] = round(
        capacity * (target_soc - arrival_soc) / 100,
        3
    )

    destination_soc = (
        target_soc
        - remaining_energy / capacity * 100
    )

    result["estimated_destination_soc_percent"] = round(
        destination_soc, 2
    )

    if target_soc <= arrival_soc:

        result["charging_status"] = (
            "CHARGING_NOT_REQUIRED_AT_STATION"
        )

        result["charging_time_minutes"] = 0.0

        return result

    charger = find_compatible_charger_power(
        station,
        vehicle
    )

    if charger is None:

        result["charging_status"] = (
            "COMPATIBLE_CHARGER_POWER_UNKNOWN"
        )

        return result

    charger_power = charger["rated_power_kw"]

    result["charger_power_kw"] = charger_power

    result["charging_connector_type"] = (
        charger["connector_type"]
    )

    charging = calculate_charging_time(

        battery_capacity_kwh=capacity,

        arrival_soc=arrival_soc,

        target_soc=target_soc,

        charger_power_kw=charger_power,

        vehicle_max_power_kw=vehicle[
            "max_charging_power_kw"
        ],

        charging_efficiency=CHARGING_EFFICIENCY,

        taper_factor=TAPER_FACTOR
    )

    result.update(charging)

    result["charging_status"] = (
        "CHARGING_DURATION_ESTIMATED"
    )

    queue_wait = station.get(
        "estimated_wait_minutes"
    )

    total_drive_time = station.get(
        "total_route_time_minutes"
    )

    drive_to_station = station.get(
        "time_to_station_minutes"
    )

    additional_time = station.get(
        "additional_time_minutes"
    )

    charging_time = charging[
        "charging_time_minutes"
    ]

    # Unknown queue time must remain unknown.

    if not valid_number(queue_wait) or queue_wait < 0:

        result["charging_status"] = (
            "DURATION_ESTIMATED_QUEUE_UNKNOWN"
        )

        return result

    if (
        valid_number(total_drive_time)
        and total_drive_time >= 0
    ):

        result["snapshot_journey_time_minutes"] = round(
            total_drive_time
            + queue_wait
            + charging_time,
            2
        )

    if (
        valid_number(drive_to_station)
        and drive_to_station >= 0
    ):

        result["time_until_charging_completed"] = round(
            drive_to_station
            + queue_wait
            + charging_time,
            2
        )

    # Preserve signed driving-time differences.
    # A faster alternative route can be negative.

    if valid_number(additional_time):

        result["journey_time_difference_minutes"] = round(
            additional_time
            + queue_wait
            + charging_time,
            2
        )

    return result


def calculate_dynamic_charging(
    stations,
    energy_result,
    vehicle_key="standard_ev"
):

    profiles = load_vehicle_profiles()

    if vehicle_key not in profiles:

        raise ValueError(
            "Unknown vehicle profile."
        )

    vehicle = profiles[vehicle_key]

    energy_summary = energy_result["summary"]

    route_distance = energy_summary[
        "route_distance_km"
    ]

    total_energy = energy_summary[
        "total_energy_kwh"
    ]

    if (
        not valid_number(route_distance)
        or route_distance <= 0
        or not valid_number(total_energy)
        or total_energy < 0
    ):

        raise ValueError(
            "Invalid route energy data."
        )

    average_energy_per_km = (
        total_energy / route_distance
    )

    results = [

        calculate_station_charging(
            station,
            vehicle,
            average_energy_per_km
        )

        for station in stations
    ]

    distribution = Counter(

        station["charging_status"]

        for station in results
    )

    known_durations = [

        station["charging_time_minutes"]

        for station in results

        if station["charging_time_minutes"]
        is not None
    ]

    known_journey_times = [

        station

        for station in results

        if station["snapshot_journey_time_minutes"]
        is not None
    ]

    return {

        "summary": {

            "vehicle": vehicle["vehicle_name"],

            "vehicle_profile": vehicle_key,

            "battery_capacity_kwh": vehicle[
                "battery_capacity_kwh"
            ],

            "max_charging_power_kw": vehicle[
                "max_charging_power_kw"
            ],

            "compatible_connectors": vehicle[
                "compatible_connectors"
            ],

            "stations_processed": len(results),

            "known_charging_durations": len(
                known_durations
            ),

            "unknown_charging_durations": (
                len(results) - len(known_durations)
            ),

            "known_snapshot_journey_times": len(
                known_journey_times
            ),

            "average_charging_time_minutes": (

                round(
                    sum(known_durations)
                    / len(known_durations),
                    2
                )

                if known_durations

                else None
            ),

            "charging_status_distribution": dict(
                distribution
            ),

            "energy_margin_percent": 10,

            "charging_efficiency_percent": 90,

            "taper_factor_percent": 80,

            "model_confidence": "PROVISIONAL"
        },

        "stations": results
    }


def run_charging_tests():

    vehicle = load_vehicle_profiles()[
        "standard_ev"
    ]

    sample = {

        "station_name": "Synthetic test station",

        "reachability_status": "WITHIN_RESERVE",

        "road_route_checked": True,

        "estimated_arrival_soc_percent": 30,

        "remaining_distance_km": 150,

        "estimated_wait_minutes": 0,

        "queue_connector_type": "IEC62196Type2CCS",

        "time_to_station_minutes": 60,

        "total_route_time_minutes": 230,

        "additional_time_minutes": -20,

        "connectors": [

            {
                "connectorType": "IEC62196Type2CCS",
                "ratedPowerKW": 60
            }
        ]
    }

    print("=" * 60)
    print("DYNAMIC CHARGING ENGINE TESTS")
    print("=" * 60)

    # Test 1: Normal charging requirement.

    result = calculate_station_charging(
        sample, vehicle, 0.17
    )

    assert result["target_soc_percent"] == 73

    assert result["charging_time_minutes"] == 32.25

    print("[PASS] Dynamic target SOC and charging duration")

    # Test 2: Vehicle charging power limitation.

    assert result["effective_power_kw"] == 36

    print("[PASS] Vehicle maximum charging power")

    # Test 3: Unknown charger power.

    missing_power = {
        **sample,
        "connectors": []
    }

    result = calculate_station_charging(
        missing_power, vehicle, 0.17
    )

    assert result["charging_time_minutes"] is None

    print("[PASS] Missing charger power")

    # Test 4: Unknown queue time.

    unknown_queue = {
        **sample,
        "estimated_wait_minutes": None
    }

    result = calculate_station_charging(
        unknown_queue, vehicle, 0.17
    )

    assert result["charging_time_minutes"] is not None

    assert result["snapshot_journey_time_minutes"] is None

    print("[PASS] Unknown queue handling")

    # Test 5: Additional charging stop required.

    long_journey = {
        **sample,
        "remaining_distance_km": 500
    }

    result = calculate_station_charging(
        long_journey, vehicle, 0.17
    )

    assert result["additional_stop_required"] is True

    print("[PASS] Additional charging stop detection")

    # Test 6: Charging not required.

    short_journey = {
        **sample,
        "remaining_distance_km": 20
    }

    result = calculate_station_charging(
        short_journey, vehicle, 0.17
    )

    assert result["charging_time_minutes"] == 0

    print("[PASS] Charging not required")

    # Test 7: Signed alternative route time.

    result = calculate_station_charging(
        sample, vehicle, 0.17
    )

    assert result[
        "journey_time_difference_minutes"
    ] == 12.25

    assert result[
        "snapshot_journey_time_minutes"
    ] == 262.25

    print("[PASS] Signed journey time comparison")

    # Test 8: Incompatible connector.

    incompatible = {

        **sample,

        "connectors": [

            {
                "connectorType": "IEC62196Type2Outlet",
                "ratedPowerKW": 22
            }
        ]
    }

    result = calculate_station_charging(
        incompatible, vehicle, 0.17
    )

    assert result["charging_time_minutes"] is None

    print("[PASS] Incompatible connector handling")

    print("\nAll 8 dynamic charging tests passed.")
    print("No API requests made.")
    print("No database records modified.")


if __name__ == "__main__":

    run_charging_tests()

