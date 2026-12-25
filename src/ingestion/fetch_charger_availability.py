
import os
import json
import time
import requests
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

SEARCH_URL = (
    "https://api.tomtom.com/search/2/nearbySearch/.json"
)

AVAILABILITY_URL = (
    "https://api.tomtom.com/search/2/chargingAvailability.json"
)

LOCATIONS = [
    {"name": "Pune", "lat": 18.5204, "lon": 73.8567},
    {"name": "Wakad", "lat": 18.5987, "lon": 73.7639},
    {"name": "Talegaon", "lat": 18.7350, "lon": 73.6750},
    {"name": "Lonavala", "lat": 18.7546, "lon": 73.4062},
    {"name": "Khandala", "lat": 18.7580, "lon": 73.3760},
    {"name": "Khopoli", "lat": 18.7850, "lon": 73.3450},
    {"name": "Khalapur", "lat": 18.8330, "lon": 73.2830},
    {"name": "Panvel", "lat": 18.9894, "lon": 73.1175},
    {"name": "Navi Mumbai", "lat": 19.0330, "lon": 73.0297},
    {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777}
]

MAX_AVAILABILITY_REQUESTS = 50


def fetch_json(url, params):

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    return response.json()


def discover_stations():

    stations = {}
    failed_searches = []

    for location in LOCATIONS:

        print(f"\nSearching near {location['name']}...")

        params = {
            "key": API_KEY,
            "lat": location["lat"],
            "lon": location["lon"],
            "radius": 15000,
            "categorySet": "7309",
            "limit": 30,
            "countrySet": "IN"
        }

        try:

            data = fetch_json(SEARCH_URL, params)

            results = data.get("results", [])

            print("Stations found:", len(results))

            for result in results:

                poi = result.get("poi") or {}
                position = result.get("position") or {}
                address = result.get("address") or {}

                sources = result.get("dataSources") or {}

                availability = (
                    sources.get("chargingAvailability") or {}
                )

                availability_id = availability.get("id")

                if not availability_id:
                    continue

                stations[availability_id] = {
                    "availability_id": availability_id,
                    "tomtom_station_id": result.get("id"),
                    "station_name": poi.get("name"),
                    "latitude": position.get("lat"),
                    "longitude": position.get("lon"),
                    "address": address.get("freeformAddress"),
                    "search_location": location["name"]
                }

        except requests.HTTPError as error:

            print("HTTP error:", error.response.status_code)
            failed_searches.append(location["name"])

            if error.response.status_code == 429:
                break

        except (requests.RequestException, ValueError) as error:

            print("Search failed:", type(error).__name__)
            failed_searches.append(location["name"])

        time.sleep(1)

    return stations, failed_searches


def calculate_occupancy(available, occupied):

    if available is None or occupied is None:
        return None

    active = available + occupied

    if active == 0:
        return None

    return round((occupied / active) * 100, 2)


def classify_status(available, occupied, total, out_of_service):

    if total and out_of_service == total:
        return "Out of service"

    if available is not None and available > 0:
        return "Available"

    if available == 0 and occupied is not None and occupied > 0:
        return "Busy"

    return "Unknown or unavailable"


def main():

    if not API_KEY:
        raise SystemExit("ERROR: TomTom API key missing.")

    print("=" * 60)
    print("REAL-TIME EV CHARGER AVAILABILITY PIPELINE")
    print("=" * 60)

    stations, failed_searches = discover_stations()

    print("\nUnique availability IDs:", len(stations))

    if not stations:
        raise SystemExit("No availability IDs found.")

    raw_records = []
    processed_records = []
    failed_requests = []

    successful_requests = 0

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    selected_stations = list(stations.values())[
        :MAX_AVAILABILITY_REQUESTS
    ]

    for station in selected_stations:

        print("\nChecking:", station["station_name"])

        params = {
            "key": API_KEY,
            "chargingAvailability": station["availability_id"]
        }

        try:

            data = fetch_json(
                AVAILABILITY_URL,
                params
            )

            collected_at = datetime.now(
                timezone.utc
            ).isoformat()

            successful_requests += 1

            raw_records.append({
                "station": station,
                "collected_at": collected_at,
                "response": data
            })

            connectors = data.get("connectors") or []

            for connector in connectors:

                availability = (
                    connector.get("availability") or {}
                )

                current = (
                    availability.get("current") or {}
                )

                available = current.get("available")
                occupied = current.get("occupied")
                reserved = current.get("reserved")
                unknown = current.get("unknown")
                out_of_service = current.get("outOfService")

                total = connector.get("total")

                occupancy = calculate_occupancy(
                    available,
                    occupied
                )

                status = classify_status(
                    available,
                    occupied,
                    total,
                    out_of_service
                )

                processed_records.append({

                    **station,

                    "connector_type": connector.get("type"),
                    "total_connectors": total,
                    "available": available,
                    "occupied": occupied,
                    "reserved": reserved,
                    "unknown": unknown,
                    "out_of_service": out_of_service,

                    "occupancy_percent": occupancy,
                    "charger_status": status,

                    "source": "TomTom",
                    "collected_at": collected_at
                })

                print(
                    connector.get("type"),
                    "| Available:", available,
                    "| Occupied:", occupied,
                    "| Status:", status
                )

        except requests.HTTPError as error:

            print("HTTP error:", error.response.status_code)

            failed_requests.append(
                station["availability_id"]
            )

            if error.response.status_code == 429:
                break

        except (requests.RequestException, ValueError) as error:

            print("Request failed:", type(error).__name__)

            failed_requests.append(
                station["availability_id"]
            )

        time.sleep(1)

    raw_file = RAW_DIR / (
        f"charger_availability_{timestamp}.json"
    )

    with open(raw_file, "w", encoding="utf-8") as file:

        json.dump(
            {
                "discovered_stations": list(stations.values()),
                "failed_searches": failed_searches,
                "failed_requests": failed_requests,
                "observations": raw_records
            },
            file,
            indent=4,
            ensure_ascii=False
        )

    if not processed_records:
        raise SystemExit(
            "No connector records returned. Raw results saved."
        )

    df = pd.DataFrame(processed_records)

    csv_file = PROCESSED_DIR / (
        f"charger_availability_{timestamp}.csv"
    )

    df.to_csv(csv_file, index=False)

    df.to_csv(
        PROCESSED_DIR / "charger_availability_latest.csv",
        index=False
    )

    print("\n" + "=" * 60)
    print("CHARGER AVAILABILITY COLLECTION SUMMARY")
    print("=" * 60)

    print("Locations requested:", len(LOCATIONS))
    print("Failed searches:", len(failed_searches))
    print("Unique availability IDs:", len(stations))
    print("Stations selected:", len(selected_stations))
    print("Successful requests:", successful_requests)
    print("Failed requests:", len(failed_requests))
    print("Connector records:", len(df))

    print("\nCONNECTOR GROUP STATUS DISTRIBUTION")
    print(df["charger_status"].value_counts())

    print("\nRaw file:", raw_file)
    print("Processed file:", csv_file)

    print("=" * 60)
    print("AVAILABILITY COLLECTION COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
