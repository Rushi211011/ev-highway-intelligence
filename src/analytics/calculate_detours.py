
import os
import json
import time
import requests
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

CANDIDATES_FILE = (
    PROCESSED_DIR / "route_charging_candidates.csv"
)

PUNE = (18.5204, 73.8567)
MUMBAI = (19.0760, 72.8777)

# Initial EV consumption assumption
ENERGY_PER_KM = 0.15

# Limit API requests during development
MAX_STATIONS = 20


def calculate_route(waypoints, departure_time):

    locations = ":".join(
        f"{lat},{lon}"
        for lat, lon in waypoints
    )

    url = (
        "https://api.tomtom.com/routing/1/"
        f"calculateRoute/{locations}/json"
    )

    params = {
        "key": API_KEY,
        "traffic": "true",
        "travelMode": "car",
        "routeType": "fastest",
        "departAt": departure_time,
        "routeRepresentation": "polyline",
        "computeTravelTimeFor": "all"
    }

    response = requests.get(
        url,
        params=params,
        timeout=60
    )

    response.raise_for_status()

    data = response.json()

    routes = data.get("routes", [])

    if not routes:
        raise ValueError("No route returned.")

    return routes[0]


def main():

    if not API_KEY:
        raise SystemExit("TomTom API key missing.")

    if not CANDIDATES_FILE.exists():
        raise SystemExit("Candidate dataset not found.")

    print("=" * 60)
    print("EV CHARGING STATION DETOUR ENGINE")
    print("=" * 60)

    candidates = pd.read_csv(CANDIDATES_FILE)

    candidates = candidates.dropna(
        subset=["latitude", "longitude"]
    )

    candidates = candidates.sort_values(
        "distance_from_route_km"
    )

    selected = candidates.head(MAX_STATIONS)

    # Use a common future departure time
    # for consistent route comparisons.

    departure_time = (
        datetime.now(timezone.utc)
        + timedelta(minutes=10)
    ).isoformat(timespec="seconds")

    print("Candidate stations:", len(candidates))
    print("Selected stations:", len(selected))

    print("\nCalculating original route...")

    try:

        baseline = calculate_route(
            [PUNE, MUMBAI],
            departure_time
        )

    except requests.HTTPError as error:

        print("Baseline HTTP error:",
              error.response.status_code)
        return

    except (requests.RequestException, ValueError) as error:

        print("Baseline failed:", type(error).__name__)
        return

    baseline_summary = baseline["summary"]

    baseline_distance = (
        baseline_summary["lengthInMeters"] / 1000
    )

    baseline_time = (
        baseline_summary["travelTimeInSeconds"] / 60
    )

    print(
        "Original distance:",
        round(baseline_distance, 2),
        "km"
    )

    print(
        "Original travel time:",
        round(baseline_time, 2),
        "minutes"
    )

    results = []
    raw_records = []
    failed_stations = []

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    for _, station in selected.iterrows():

        station_name = station["station_name"]

        print("\n" + "-" * 60)
        print("Checking:", station_name)

        charger = (
            float(station["latitude"]),
            float(station["longitude"])
        )

        try:

            route = calculate_route(
                [PUNE, charger, MUMBAI],
                departure_time
            )

            summary = route["summary"]
            legs = route.get("legs", [])

            if len(legs) < 2:
                raise ValueError("Incomplete route legs.")

            first_leg = legs[0]["summary"]
            second_leg = legs[1]["summary"]

            total_distance = (
                summary["lengthInMeters"] / 1000
            )

            total_time = (
                summary["travelTimeInSeconds"] / 60
            )

            distance_to_station = (
                first_leg["lengthInMeters"] / 1000
            )

            time_to_station = (
                first_leg["travelTimeInSeconds"] / 60
            )

            remaining_distance = (
                second_leg["lengthInMeters"] / 1000
            )

            additional_distance = (
                total_distance - baseline_distance
            )

            additional_time = (
                total_time - baseline_time
            )

            additional_energy = (
                additional_distance * ENERGY_PER_KM
            )

            energy_to_station = (
                distance_to_station * ENERGY_PER_KM
            )

            traffic_delay = summary.get(
                "trafficDelayInSeconds"
            )

            if traffic_delay is not None:
                traffic_delay = traffic_delay / 60

            collected_at = datetime.now(
                timezone.utc
            ).isoformat()

            results.append({

                "availability_id":
                    station["availability_id"],

                "station_name": station_name,

                "latitude": station["latitude"],

                "longitude": station["longitude"],

                "distance_from_route_km":
                    station["distance_from_route_km"],

                "baseline_distance_km":
                    round(baseline_distance, 3),

                "baseline_travel_time_minutes":
                    round(baseline_time, 2),

                "distance_to_station_km":
                    round(distance_to_station, 3),

                "time_to_station_minutes":
                    round(time_to_station, 2),

                "remaining_distance_km":
                    round(remaining_distance, 3),

                "total_route_distance_km":
                    round(total_distance, 3),

                "total_route_time_minutes":
                    round(total_time, 2),

                "additional_distance_km":
                    round(additional_distance, 3),

                "additional_time_minutes":
                    round(additional_time, 2),

                "estimated_additional_energy_kwh":
                    round(additional_energy, 3),

                "estimated_energy_to_station_kwh":
                    round(energy_to_station, 3),

                "traffic_delay_minutes":
                    traffic_delay,

                "energy_assumption_kwh_per_km":
                    ENERGY_PER_KM,

                "departure_time": departure_time,

                "collected_at": collected_at,

                "source": "TomTom"
            })

            raw_records.append({
                "availability_id":
                    station["availability_id"],
                "station_name": station_name,
                "collected_at": collected_at,
                "route": route
            })

            print(
                "Distance to station:",
                round(distance_to_station, 2),
                "km"
            )

            print(
                "Time to station:",
                round(time_to_station, 2),
                "minutes"
            )

            print(
                "Additional distance:",
                round(additional_distance, 2),
                "km"
            )

            print(
                "Additional time:",
                round(additional_time, 2),
                "minutes"
            )

            print(
                "Estimated additional energy:",
                round(additional_energy, 3),
                "kWh"
            )

        except requests.HTTPError as error:

            status = error.response.status_code

            print("HTTP error:", status)

            failed_stations.append(str(station_name))

            if status == 429:
                print("API request limit reached.")
                break

        except (
            requests.RequestException,
            ValueError,
            KeyError
        ) as error:

            print("Request failed:", type(error).__name__)

            failed_stations.append(str(station_name))

        time.sleep(1)

    raw_file = RAW_DIR / (
        f"detour_routes_{timestamp}.json"
    )

    with open(raw_file, "w", encoding="utf-8") as file:

        json.dump(
            {
                "baseline_route": baseline,
                "departure_time": departure_time,
                "failed_stations": failed_stations,
                "station_routes": raw_records
            },
            file,
            indent=4,
            default=str
        )

    if not results:
        raise SystemExit("No valid detour results.")

    df = pd.DataFrame(results)

    df = df.sort_values(
        "additional_time_minutes"
    )

    output_file = PROCESSED_DIR / (
        f"station_detours_{timestamp}.csv"
    )

    df.to_csv(output_file, index=False)

    df.to_csv(
        PROCESSED_DIR / "station_detours_latest.csv",
        index=False
    )

    print("\n" + "=" * 60)
    print("DETOUR CALCULATION SUMMARY")
    print("=" * 60)

    print("Total candidates:", len(candidates))
    print("Selected stations:", len(selected))
    print("Successful calculations:", len(df))
    print("Failed calculations:", len(failed_stations))

    print(
        "Unattempted selected stations:",
        len(selected) - len(df) - len(failed_stations)
    )

    print("\nTOP 5 LOWEST-TIME DETOURS")

    print(
        df[
            [
                "station_name",
                "additional_distance_km",
                "additional_time_minutes",
                "estimated_additional_energy_kwh"
            ]
        ].head(5).to_string(index=False)
    )

    print("\nRaw file:", raw_file)
    print("Processed file:", output_file)

    print("=" * 60)
    print("DETOUR CALCULATION COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
