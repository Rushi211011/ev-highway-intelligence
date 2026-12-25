
import math
import json

from datetime import datetime


MAX_ENDPOINT_DISTANCE_KM = 1.0
MAX_WAYPOINT_DISTANCE_KM = 0.5
DISTANCE_TOLERANCE_METERS = 100
TIME_TOLERANCE_SECONDS = 10


def haversine_distance(point1, point2):

    lat1, lon1 = map(math.radians, point1)
    lat2, lon2 = map(math.radians, point2)

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    return 6371 * 2 * math.asin(math.sqrt(a))


def coordinates(point):

    return (
        float(point["latitude"]),
        float(point["longitude"])
    )


def parse_timestamp(value):

    result = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.tzinfo is None:
        raise ValueError("Missing timezone.")

    return result


def validate_route(
    baseline,
    alternative,
    origin,
    charger,
    destination
):

    checks = {}
    metrics = {}

    def report():

        return {
            "validation_status": (
                "STRUCTURAL_CHECKS_PASSED"
                if checks and all(checks.values())
                else "VALIDATION_FAILED"
            ),
            "checks": checks,
            "metrics": metrics,
            "model_confidence": "PROVISIONAL"
        }

    try:

        legs = alternative["legs"]
        summary = alternative["summary"]

        checks["two_route_legs"] = len(legs) == 2

        if not checks["two_route_legs"]:
            return report()

        first_points = legs[0]["points"]
        second_points = legs[1]["points"]

        baseline_points = baseline["route_points"]

        checks["geometry_available"] = bool(
            first_points
            and second_points
            and baseline_points
        )

        if not checks["geometry_available"]:
            return report()

        baseline_origin_error = haversine_distance(
            origin,
            coordinates(baseline_points[0])
        )

        baseline_destination_error = haversine_distance(
            destination,
            coordinates(baseline_points[-1])
        )

        alternative_origin_error = haversine_distance(
            origin,
            coordinates(first_points[0])
        )

        alternative_destination_error = haversine_distance(
            destination,
            coordinates(second_points[-1])
        )

        charger_arrival_error = haversine_distance(
            charger,
            coordinates(first_points[-1])
        )

        charger_departure_error = haversine_distance(
            charger,
            coordinates(second_points[0])
        )

        waypoint_gap = haversine_distance(
            coordinates(first_points[-1]),
            coordinates(second_points[0])
        )

        metrics.update({

            "baseline_origin_error_km":
                round(baseline_origin_error, 4),

            "baseline_destination_error_km":
                round(baseline_destination_error, 4),

            "alternative_origin_error_km":
                round(alternative_origin_error, 4),

            "alternative_destination_error_km":
                round(alternative_destination_error, 4),

            "charger_arrival_error_km":
                round(charger_arrival_error, 4),

            "charger_departure_error_km":
                round(charger_departure_error, 4),

            "waypoint_gap_km":
                round(waypoint_gap, 4)
        })

        checks["baseline_origin_valid"] = (
            baseline_origin_error
            <= MAX_ENDPOINT_DISTANCE_KM
        )

        checks["baseline_destination_valid"] = (
            baseline_destination_error
            <= MAX_ENDPOINT_DISTANCE_KM
        )

        checks["alternative_origin_valid"] = (
            alternative_origin_error
            <= MAX_ENDPOINT_DISTANCE_KM
        )

        checks["alternative_destination_valid"] = (
            alternative_destination_error
            <= MAX_ENDPOINT_DISTANCE_KM
        )

        checks["charger_arrival_valid"] = (
            charger_arrival_error
            <= MAX_WAYPOINT_DISTANCE_KM
        )

        checks["charger_departure_valid"] = (
            charger_departure_error
            <= MAX_WAYPOINT_DISTANCE_KM
        )

        checks["waypoint_continuity_valid"] = (
            waypoint_gap <= MAX_WAYPOINT_DISTANCE_KM
        )

        total_leg_distance = sum(
            leg["summary"]["lengthInMeters"]
            for leg in legs
        )

        total_leg_time = sum(
            leg["summary"]["travelTimeInSeconds"]
            for leg in legs
        )

        distance_difference = abs(
            total_leg_distance
            - summary["lengthInMeters"]
        )

        time_difference = abs(
            total_leg_time
            - summary["travelTimeInSeconds"]
        )

        metrics["leg_distance_difference_m"] = (
            distance_difference
        )

        metrics["leg_time_difference_seconds"] = (
            time_difference
        )

        checks["leg_distance_consistent"] = (
            distance_difference
            <= DISTANCE_TOLERANCE_METERS
        )

        checks["leg_duration_consistent"] = (
            time_difference
            <= TIME_TOLERANCE_SECONDS
        )

        checks["positive_route_metrics"] = all(
            math.isfinite(value) and value > 0
            for value in [
                baseline["distance_km"],
                baseline["travel_time_minutes"],
                summary["lengthInMeters"],
                summary["travelTimeInSeconds"]
            ]
        )

        baseline_departure = parse_timestamp(
            baseline["departure_time"]
        )

        alternative_departure = parse_timestamp(
            summary["departureTime"]
        )

        departure_difference = abs(
            (
                alternative_departure
                - baseline_departure
            ).total_seconds()
        )

        checks["common_departure_time"] = (
            departure_difference <= 1
        )

        metrics["departure_difference_seconds"] = (
            departure_difference
        )

        baseline_distance = baseline["distance_km"]

        alternative_distance = (
            summary["lengthInMeters"] / 1000
        )

        baseline_time = baseline["travel_time_minutes"]

        alternative_time = (
            summary["travelTimeInSeconds"] / 60
        )

        additional_distance = (
            alternative_distance - baseline_distance
        )

        additional_time = (
            alternative_time - baseline_time
        )

        metrics.update({

            "baseline_distance_km":
                baseline_distance,

            "alternative_distance_km":
                round(alternative_distance, 3),

            "baseline_time_minutes":
                baseline_time,

            "alternative_time_minutes":
                round(alternative_time, 2),

            "additional_distance_km":
                round(additional_distance, 3),

            "additional_time_minutes":
                round(additional_time, 2),

            "baseline_geometry_points":
                len(baseline_points),

            "alternative_geometry_points":
                len(first_points) + len(second_points),

            "shorter_alternative_reported":
                additional_time < 0,

            "route_comparison_status":
                "REVIEW_REQUIRED"
                if additional_time < 0
                else "NONNEGATIVE_DIFFERENCE"
        })

        return report()

    except (
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        OverflowError
    ) as error:

        checks["required_route_data_valid"] = False

        metrics["error_type"] = type(error).__name__

        return report()


def run_validation_tests():

    from copy import deepcopy

    origin = (18.5, 73.8)
    charger = (18.0, 74.0)
    destination = (17.0, 74.2)

    timestamp = "2026-12-25T00:00:00+05:30"

    def point(coords):

        return {
            "latitude": coords[0],
            "longitude": coords[1]
        }

    baseline = {

        "distance_km": 200,

        "travel_time_minutes": 240,

        "departure_time": timestamp,

        "route_points": [
            point(origin),
            point(destination)
        ]
    }

    alternative = {

        "summary": {
            "lengthInMeters": 190000,
            "travelTimeInSeconds": 13200,
            "departureTime": timestamp
        },

        "legs": [
            {
                "summary": {
                    "lengthInMeters": 70000,
                    "travelTimeInSeconds": 4800
                },
                "points": [
                    point(origin),
                    point(charger)
                ]
            },
            {
                "summary": {
                    "lengthInMeters": 120000,
                    "travelTimeInSeconds": 8400
                },
                "points": [
                    point(charger),
                    point(destination)
                ]
            }
        ]
    }

    def validate(route):

        return validate_route(
            baseline,
            route,
            origin,
            charger,
            destination
        )

    print("=" * 60)
    print("ROUTE VALIDATION ENGINE TESTS")
    print("=" * 60)

    result = validate(alternative)

    assert result["validation_status"] == (
        "STRUCTURAL_CHECKS_PASSED"
    )

    print("[PASS] Valid route structure")

    assert result["metrics"][
        "additional_time_minutes"
    ] == -20

    print("[PASS] Signed route-time difference")

    wrong_origin = deepcopy(alternative)

    wrong_origin["legs"][0]["points"][0] = {
        "latitude": 19.5,
        "longitude": 73.8
    }

    assert validate(wrong_origin)[
        "validation_status"
    ] == "VALIDATION_FAILED"

    print("[PASS] Incorrect origin detection")

    wrong_destination = deepcopy(alternative)

    wrong_destination["legs"][1]["points"][-1] = {
        "latitude": 16.0,
        "longitude": 74.2
    }

    assert validate(wrong_destination)[
        "validation_status"
    ] == "VALIDATION_FAILED"

    print("[PASS] Incorrect destination detection")

    wrong_charger = deepcopy(alternative)

    wrong_charger["legs"][0]["points"][-1] = {
        "latitude": 19.0,
        "longitude": 74.0
    }

    assert validate(wrong_charger)[
        "validation_status"
    ] == "VALIDATION_FAILED"

    print("[PASS] Incorrect charger waypoint detection")

    wrong_distance = deepcopy(alternative)

    wrong_distance["summary"][
        "lengthInMeters"
    ] = 250000

    assert validate(wrong_distance)[
        "validation_status"
    ] == "VALIDATION_FAILED"

    print("[PASS] Leg distance consistency")

    wrong_duration = deepcopy(alternative)

    wrong_duration["summary"][
        "travelTimeInSeconds"
    ] = 15000

    assert validate(wrong_duration)[
        "validation_status"
    ] == "VALIDATION_FAILED"

    print("[PASS] Leg duration consistency")

    wrong_departure = deepcopy(alternative)

    wrong_departure["summary"][
        "departureTime"
    ] = "2026-12-25T01:00:00+05:30"

    assert validate(wrong_departure)[
        "validation_status"
    ] == "VALIDATION_FAILED"

    print("[PASS] Departure timestamp consistency")

    missing_geometry = deepcopy(alternative)

    missing_geometry["legs"][0]["points"] = []

    assert validate(missing_geometry)[
        "validation_status"
    ] == "VALIDATION_FAILED"

    print("[PASS] Missing geometry detection")

    missing_leg = deepcopy(alternative)

    missing_leg["legs"].pop()

    assert validate(missing_leg)[
        "validation_status"
    ] == "VALIDATION_FAILED"

    print("[PASS] Missing route leg detection")

    print("\nAll 10 route validation tests passed.")
    print("No API requests made.")
    print("No database records modified.")


if __name__ == "__main__":

    run_validation_tests()
