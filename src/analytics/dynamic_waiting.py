import math

from src.analytics.effective_waiting_time import (
    calculate_effective_waiting_time
)


def valid_number(value):

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def calculate_dynamic_waiting(station):

    result = {
        "charging_stop_overhead_minutes": None,
        "effective_waiting_time_minutes": None,
        "snapshot_journey_time_minutes": None,
        "journey_time_difference_minutes": None,
        "time_until_charging_completed": None,
        "route_comparison_status": "PENDING",
        "waiting_calculation_status": "PENDING",
        "waiting_model_confidence": "PROVISIONAL"
    }

    validation = station.get("route_validation") or {}

    metrics = validation.get("metrics") or {}

    comparison_status = metrics.get(
        "route_comparison_status",
        "PENDING"
    )

    result["route_comparison_status"] = comparison_status

    validation_status = station.get(
        "route_validation_status",
        "PENDING"
    )

    if validation_status == "VALIDATION_FAILED":

        result["waiting_calculation_status"] = (
            "INVALID_ROUTE"
        )

        return result

    queue = station.get("estimated_wait_minutes")

    charging = station.get("charging_time_minutes")

    driving = station.get("total_route_time_minutes")

    detour = station.get("additional_time_minutes")

    drive_to_station = station.get(
        "time_to_station_minutes"
    )

    if not valid_number(charging) or charging < 0:

        result["waiting_calculation_status"] = (
            "CHARGING_DURATION_UNKNOWN"
        )

        return result

    if not valid_number(queue) or queue < 0:

        result["waiting_calculation_status"] = (
            "QUEUE_DURATION_UNKNOWN"
        )

        return result

    # Independent charging stop overhead.

    stop_time = queue + charging

    result["charging_stop_overhead_minutes"] = round(
        stop_time, 2
    )

    if valid_number(drive_to_station) and drive_to_station >= 0:

        result["time_until_charging_completed"] = round(
            drive_to_station + stop_time, 2
        )

    if valid_number(driving) and driving > 0:

        result["snapshot_journey_time_minutes"] = round(
            driving + stop_time, 2
        )

    # Preserve signed differences without claiming savings.

    if valid_number(detour):

        result["journey_time_difference_minutes"] = round(
            detour + stop_time, 2
        )

    # Structural validation alone is insufficient.

    if validation_status != "STRUCTURAL_CHECKS_PASSED":

        result["waiting_calculation_status"] = (
            "ROUTE_VALIDATION_PENDING"
        )

        return result

    if not valid_number(detour):

        result["waiting_calculation_status"] = (
            "DETOUR_DURATION_UNKNOWN"
        )

        return result

    if detour < 0 or comparison_status == "REVIEW_REQUIRED":

        result["waiting_calculation_status"] = (
            "ROUTE_COMPARISON_REVIEW_REQUIRED"
        )

        return result

    # Explicit comparison approval is required.
    # This is a new approval flag, not an existing API field.

    if station.get("route_comparison_verified") is not True:

        result["waiting_calculation_status"] = (
            "ROUTE_COMPARISON_UNVERIFIED"
        )

        return result

    if (
        not valid_number(driving)
        or driving <= 0
        or not valid_number(drive_to_station)
        or drive_to_station < 0
        or drive_to_station > driving
    ):

        result["waiting_calculation_status"] = (
            "INVALID_DRIVING_DURATION"
        )

        return result

    waiting = calculate_effective_waiting_time(
        drive_time_minutes=drive_to_station,
        detour_time_minutes=detour,
        queue_wait_minutes=queue,
        charging_time_minutes=charging
    )

    result["effective_waiting_time_minutes"] = waiting[
        "effective_waiting_time_minutes"
    ]

    result["waiting_calculation_status"] = (
        "EFFECTIVE_WAIT_ESTIMATED"
    )

    return result


def run_waiting_tests():

    print("=" * 60)
    print("DYNAMIC EFFECTIVE WAITING TIME TESTS")
    print("=" * 60)

    station = {
        "estimated_wait_minutes": 10,
        "charging_time_minutes": 30,
        "total_route_time_minutes": 220,
        "time_to_station_minutes": 80,
        "additional_time_minutes": 5,
        "route_validation_status": "STRUCTURAL_CHECKS_PASSED",
        "route_comparison_verified": True,
        "route_validation": {
            "metrics": {
                "route_comparison_status": "VERIFIED"
            }
        }
    }

    # Test 1: Normal effective waiting calculation.

    result = calculate_dynamic_waiting(station)

    assert result["effective_waiting_time_minutes"] == 45
    assert result["charging_stop_overhead_minutes"] == 40
    assert result["snapshot_journey_time_minutes"] == 260

    print("[PASS] Valid effective waiting calculation")

    # Test 2: Unknown queue.

    candidate = dict(station)
    candidate["estimated_wait_minutes"] = None

    result = calculate_dynamic_waiting(candidate)

    assert result["effective_waiting_time_minutes"] is None
    assert result["snapshot_journey_time_minutes"] is None

    print("[PASS] Unknown queue protection")

    # Test 3: Negative route-time difference.

    candidate = dict(station)
    candidate["additional_time_minutes"] = -46.65
    candidate["estimated_wait_minutes"] = 0
    candidate["charging_time_minutes"] = 33.35

    result = calculate_dynamic_waiting(candidate)

    assert result["effective_waiting_time_minutes"] is None
    assert result["journey_time_difference_minutes"] == -13.30

    print("[PASS] Negative detour savings protection")

    # Test 4: Missing route validation.

    candidate = dict(station)
    candidate["route_validation_status"] = "PENDING"

    result = calculate_dynamic_waiting(candidate)

    assert result["effective_waiting_time_minutes"] is None
    assert result["charging_stop_overhead_minutes"] == 40

    print("[PASS] Pending route validation protection")

    # Test 5: Invalid route.

    candidate = dict(station)
    candidate["route_validation_status"] = "VALIDATION_FAILED"

    result = calculate_dynamic_waiting(candidate)

    assert result["waiting_calculation_status"] == "INVALID_ROUTE"

    print("[PASS] Invalid route protection")

    # Test 6: Unverified route comparison.

    candidate = dict(station)
    candidate["route_comparison_verified"] = False

    result = calculate_dynamic_waiting(candidate)

    assert result["effective_waiting_time_minutes"] is None

    print("[PASS] Unverified comparison protection")

    # Test 7: Missing charging duration.

    candidate = dict(station)
    candidate["charging_time_minutes"] = None

    result = calculate_dynamic_waiting(candidate)

    assert result["charging_stop_overhead_minutes"] is None

    print("[PASS] Unknown charging duration protection")

    # Test 8: Zero queue is a valid snapshot.

    candidate = dict(station)
    candidate["estimated_wait_minutes"] = 0

    result = calculate_dynamic_waiting(candidate)

    assert result["effective_waiting_time_minutes"] == 35
    assert result["charging_stop_overhead_minutes"] == 30

    print("[PASS] Zero queue handling")

    # Test 9: Route comparison requires review.

    candidate = dict(station)

    candidate["route_validation"] = {
        "metrics": {
            "route_comparison_status": "REVIEW_REQUIRED"
        }
    }

    result = calculate_dynamic_waiting(candidate)

    assert result["effective_waiting_time_minutes"] is None

    print("[PASS] Route comparison review protection")

    # Test 10: Charging completion time.

    result = calculate_dynamic_waiting(station)

    assert result["time_until_charging_completed"] == 120

    print("[PASS] Charging completion time")

    print("\nAll 10 dynamic waiting tests passed.")
    print("No API requests made.")
    print("No database records modified.")


if __name__ == "__main__":

    run_waiting_tests()