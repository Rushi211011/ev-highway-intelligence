
import os
import json
import time
import requests

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

# Project configuration
BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("OPEN_CHARGE_MAP_API_KEY")
API_URL = "https://api.openchargemap.io/v3/poi/"

RAW_DIR = BASE_DIR / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

LOCATIONS = [
    {"name": "Pune", "lat": 18.5204, "lon": 73.8567},
    {"name": "Wakad", "lat": 18.5987, "lon": 73.7639},
    {"name": "Talegaon", "lat": 18.7350, "lon": 73.6750},
    {"name": "Lonavala", "lat": 18.7546, "lon": 73.4062},
    {"name": "Khandala", "lat": 18.7580, "lon": 73.3760},
    {"name": "Khopoli", "lat": 18.7850, "lon": 73.3450},
    {"name": "Panvel", "lat": 18.9894, "lon": 73.1175},
    {"name": "Navi Mumbai", "lat": 19.0330, "lon": 73.0297},
    {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777},
]


def fetch_stations(location):

    params = {
        "output": "json",
        "countrycode": "IN",
        "latitude": location["lat"],
        "longitude": location["lon"],
        "distance": 15,
        "distanceunit": "KM",
        "maxresults": 100,
        "compact": "false",
        "verbose": "false"
    }

    headers = {
        "X-API-Key": API_KEY
    }

    response = requests.get(
        API_URL,
        params=params,
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    return response.json()


def main():

    if not API_KEY:
        raise SystemExit("ERROR: API key missing.")

    all_stations = []
    raw_responses = []
    successful_locations = []
    failed_locations = []

    collected_at = datetime.now(timezone.utc)

    print("=" * 60)
    print("PUNE-MUMBAI EV CHARGING STATION COLLECTION")
    print("=" * 60)

    for location in LOCATIONS:

        try:

            print(f"\nFetching stations near {location['name']}...")

            stations = fetch_stations(location)

            if not isinstance(stations, list):
                raise ValueError("Unexpected API response")

            print(f"Stations received: {len(stations)}")

            if len(stations) == 100:
                print("WARNING: Result limit reached.")

            raw_responses.append({
                "location": location,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "stations": stations
            })

            all_stations.extend(stations)
            successful_locations.append(location["name"])

        except (requests.RequestException, ValueError) as error:

            print(f"ERROR: {error}")
            failed_locations.append(location["name"])

        time.sleep(1)

    if not successful_locations:
        raise SystemExit("ERROR: All API requests failed.")

    # Validate station IDs
    valid_stations = [
        station for station in all_stations
        if station.get("ID") is not None
    ]

    # Remove duplicate station IDs
    unique_stations = {
        station["ID"]: station
        for station in valid_stations
    }

    final_stations = list(unique_stations.values())

    duplicates_removed = (
        len(valid_stations) - len(final_stations)
    )

    invalid_records = (
        len(all_stations) - len(valid_stations)
    )

    timestamp = collected_at.strftime("%Y%m%d_%H%M%S")

    raw_file = RAW_DIR / f"ocm_raw_{timestamp}.json"

    with open(raw_file, "w", encoding="utf-8") as file:
        json.dump(raw_responses, file, indent=4, ensure_ascii=False)

    output_file = RAW_DIR / f"charging_stations_{timestamp}.json"

    output_data = {
        "source": "Open Charge Map",
        "corridor": "Pune-Mumbai",
        "collected_at": collected_at.isoformat(),
        "successful_locations": successful_locations,
        "failed_locations": failed_locations,
        "total_records_received": len(all_stations),
        "duplicates_removed": duplicates_removed,
        "invalid_records": invalid_records,
        "total_stations": len(final_stations),
        "stations": final_stations
    }

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(output_data, file, indent=4, ensure_ascii=False)

    print("\n" + "=" * 60)
    print("DATA COLLECTION SUMMARY")
    print("=" * 60)

    print(f"Locations requested: {len(LOCATIONS)}")
    print(f"Successful locations: {len(successful_locations)}")
    print(f"Failed locations: {len(failed_locations)}")
    print(f"Total records received: {len(all_stations)}")
    print(f"Duplicates removed: {duplicates_removed}")
    print(f"Invalid records: {invalid_records}")
    print(f"Unique charging stations: {len(final_stations)}")

    print(f"\nRaw API responses: {raw_file}")
    print(f"Unique station dataset: {output_file}")

    print("=" * 60)
    print("DATA COLLECTION COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
