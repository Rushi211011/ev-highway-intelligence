
import json
import time
import requests

from datetime import datetime, timezone

from src.analytics.estimate_queue_waiting import (
    estimate_wait,
    run_model_tests
)

from src.ingestion.dynamic_availability import (
    find_availability_id
)

from src.ingestion.dynamic_corridor_search import (
    fetch_availability
)


MAX_LOOKUP_REQUESTS = 5
MAX_AVAILABILITY_REQUESTS = 5
REQUEST_DELAY = 1


def estimate_connector_queue(connector):

    connector_type = connector.get("type")

    total = connector.get("total")

    current = (
        connector.get("availability") or {}
    ).get("current") or {}

    counts = [
        total,
        current.get("available"),
        current.get("occupied"),
        current.get("reserved"),
        current.get("unknown"),
        current.get("outOfService")
    ]

    if any(type(value) is not int for value in counts):

        estimated = lower = upper = None
        method = "Missing or invalid connector counts"
        confidence = "Unknown"

    else:

        (
            estimated,
            lower,
            upper,
            method,
            confidence
        ) = estimate_wait(
            connector_type,
            *counts
        )

    return {
        "connector_type": connector_type,
        "total_connectors": total,
        "available": current.get("available"),
        "occupied": current.get("occupied"),
        "reserved": current.get("reserved"),
        "unknown": current.get("unknown"),
        "out_of_service": current.get("outOfService"),
        "estimated_wait_minutes": estimated,
        "lower_wait_minutes": lower,
        "upper_wait_minutes": upper,
        "estimation_method": method,
        "confidence_level": confidence
    }


def calculate_dynamic_queue(
    stations,
    compatible_connector_types=None
):

    results = []

    lookup_requests = 0
    availability_requests = 0

    successful_requests = 0
    failed_requests = 0

    rate_limited = False

    checked_ids = {}

    for original_station in stations:

        station = dict(original_station)

        station.update({
            "queue_status": "Unknown",
            "estimated_wait_minutes": None,
            "lower_wait_minutes": None,
            "upper_wait_minutes": None,
            "arrival_wait_minutes": None,
            "queue_connector_type": None,
            "queue_confidence": "Unknown",
            "connector_queue_estimates": [],
            "availability_status": "Unknown",
            "availability_collected_at": None,
            "live_connector_status": [],
            "queue_observed_at": None
        })

        results.append(station)

        print(
            "\nChecking:",
            station.get("station_name")
        )

        if rate_limited:

            station["queue_status"] = "Rate limited"
            continue

        availability_id = station.get(
            "availability_id"
        )

        if not availability_id:

            if lookup_requests >= MAX_LOOKUP_REQUESTS:

                station["queue_status"] = (
                    "Lookup limit reached"
                )

                continue

            lookup_requests += 1

            try:

                availability_id = find_availability_id(
                    station
                )

                station["availability_id"] = (
                    availability_id
                )

                station["availability_supported"] = (
                    bool(availability_id)
                )

            except requests.HTTPError as error:

                status = error.response.status_code

                station["queue_status"] = (
                    f"Lookup HTTP {status}"
                )

                if status == 429:
                    rate_limited = True

                continue

            except (
                requests.RequestException,
                ValueError,
                RuntimeError
            ):

                station["queue_status"] = (
                    "Availability lookup failed"
                )

                continue

            finally:

                time.sleep(REQUEST_DELAY)

        if not availability_id:

            station["queue_status"] = (
                "No availability ID"
            )

            continue

        if availability_id in checked_ids:

            data, observed_at = checked_ids[
                availability_id
            ]

        else:

            if (
                availability_requests
                >= MAX_AVAILABILITY_REQUESTS
            ):

                station["queue_status"] = (
                    "Availability request limit reached"
                )

                continue

            availability_requests += 1

            try:

                data = fetch_availability(
                    availability_id
                )

                observed_at = datetime.now(
                    timezone.utc
                ).isoformat()

                checked_ids[availability_id] = (
                    data,
                    observed_at
                )

                successful_requests += 1

            except requests.HTTPError as error:

                failed_requests += 1

                status = error.response.status_code

                station["queue_status"] = (
                    f"Availability HTTP {status}"
                )

                if status == 429:
                    rate_limited = True

                continue

            except (
                requests.RequestException,
                RuntimeError,
                ValueError
            ) as error:

                failed_requests += 1

                station["queue_status"] = (
                    "Availability request failed"
                )

                if "HTTP 429" in str(error):
                    rate_limited = True

                continue

            finally:

                time.sleep(REQUEST_DELAY)

        connectors = data.get("connectors") or []

        estimates = [
            estimate_connector_queue(connector)
            for connector in connectors
        ]

        station["connector_queue_estimates"] = (
            estimates
        )

        station["queue_observed_at"] = observed_at

        station["availability_collected_at"] = (
            observed_at
        )

        station["live_connector_status"] = [
            {
                "connector_type": connector.get("type"),
                "total": connector.get("total"),
                "current": (
                    connector.get("availability") or {}
                ).get("current") or {}
            }
            for connector in connectors
            if (
                connector.get("availability") or {}
            ).get("current")
        ]

        if station["live_connector_status"]:

            station["availability_status"] = (
                "Status received"
            )

        if compatible_connector_types is None:

            station["connector_compatibility"] = (
                "NOT_VERIFIED"
            )

            station["queue_status"] = (
                "Connector compatibility required"
            )

            continue

        compatible = [
            item
            for item in estimates
            if item["connector_type"]
            in compatible_connector_types
        ]

        if not compatible:

            station["queue_status"] = (
                "No compatible connector reported"
            )

            continue

        station["connector_compatibility"] = (
            "MATCHING_TYPE_REPORTED"
        )

        usable = [
            item
            for item in compatible
            if item["estimated_wait_minutes"]
            is not None
        ]

        if not usable:

            station["queue_status"] = (
                "No usable waiting estimate"
            )

            continue

        best = min(
            usable,
            key=lambda item: (
                item["estimated_wait_minutes"]
            )
        )

        station.update({

            "queue_status": (
                "Available at observation time"
                if best["estimated_wait_minutes"] == 0
                else "Estimated connector wait"
            ),

            "estimated_wait_minutes": best[
                "estimated_wait_minutes"
            ],

            "lower_wait_minutes": best[
                "lower_wait_minutes"
            ],

            "upper_wait_minutes": best[
                "upper_wait_minutes"
            ],

            "queue_connector_type": best[
                "connector_type"
            ],

            "queue_confidence": best[
                "confidence_level"
            ]
        })

        print(
            "Estimated wait:",
            station["estimated_wait_minutes"],
            "minutes"
        )

    numeric_estimates = [
        station["estimated_wait_minutes"]
        for station in results
        if station["estimated_wait_minutes"]
        is not None
    ]

    return {

        "summary": {

            "stations_processed": len(results),

            "lookup_requests": lookup_requests,

            "availability_requests": (
                availability_requests
            ),

            "successful_availability_requests": (
                successful_requests
            ),

            "failed_availability_requests": (
                failed_requests
            ),

            "numeric_wait_estimates": len(
                numeric_estimates
            ),

            "unknown_wait_estimates": (
                len(results) - len(numeric_estimates)
            ),

            "average_wait_minutes": (
                round(
                    sum(numeric_estimates)
                    / len(numeric_estimates),
                    2
                )
                if numeric_estimates
                else None
            ),

            "rate_limited": rate_limited,

            "model_type": (
                "Snapshot-based residual session heuristic"
            ),

            "model_confidence": "PROVISIONAL",

            "collected_at": datetime.now(
                timezone.utc
            ).isoformat()
        },

        "stations": results
    }


def run_dynamic_queue_tests():

    run_model_tests()

    cases = [
        ("Available", 1, 1, 0, 0, 0, 0, 0),
        ("One occupied", 1, 0, 1, 0, 0, 0, 20),
        ("Two occupied", 2, 0, 2, 0, 0, 0, 13.333),
        ("Out of service", 2, 0, 0, 0, 0, 2, None),
        ("Reserved", 1, 0, 0, 1, 0, 0, None),
        ("Unknown", 2, 0, 0, 0, 2, 0, None),
        ("Missing data", 2, None, 1, 0, 0, 0, None)
    ]

    print("\nDYNAMIC QUEUE MODEL TESTS")
    print("=" * 60)

    for case in cases:

        (
            name,
            total,
            available,
            occupied,
            reserved,
            unknown,
            out_of_service,
            expected
        ) = case

        connector = {

            "type": "IEC62196Type2CCS",

            "total": total,

            "availability": {

                "current": {

                    "available": available,
                    "occupied": occupied,
                    "reserved": reserved,
                    "unknown": unknown,
                    "outOfService": out_of_service
                }
            }
        }

        result = estimate_connector_queue(
            connector
        )

        actual = result["estimated_wait_minutes"]

        assert actual == expected, (
            f"{name}: expected {expected}, got {actual}"
        )

        print(
            f"[PASS] {name}: "
            f"{actual} minutes"
        )

    print("\nAll 7 dynamic queue tests passed.")
    print("No API requests made.")
    print("No database records modified.")


if __name__ == "__main__":

    run_dynamic_queue_tests()
