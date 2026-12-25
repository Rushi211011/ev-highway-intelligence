
import os
import json
import requests

from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

if not API_KEY:
    raise SystemExit("ERROR: TomTom API key missing.")

SEARCH_URL = (
    "https://api.tomtom.com/search/2/"
    "nearbySearch/.json"
)

AVAILABILITY_URL = (
    "https://api.tomtom.com/search/2/"
    "chargingAvailability.json"
)

LOCATIONS = [
    {"name": "Pune", "lat": 18.5204, "lon": 73.8567},
    {"name": "Lonavala", "lat": 18.7546, "lon": 73.4062},
    {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777}
]


def fetch_json(url, params):

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    print("HTTP Status Code:", response.status_code)

    response.raise_for_status()

    return response.json()


def search_stations(location):

    params = {
        "key": API_KEY,
        "lat": location["lat"],
        "lon": location["lon"],
        "radius": 15000,
        "categorySet": "7309",
        "limit": 30,
        "countrySet": "IN"
    }

    data = fetch_json(SEARCH_URL, params)

    return data.get("results", [])


def check_availability(availability_id):

    params = {
        "key": API_KEY,
        "chargingAvailability": availability_id
    }

    return fetch_json(AVAILABILITY_URL, params)


def main():

    print("=" * 60)
    print("EV CHARGER AVAILABILITY TEST")
    print("=" * 60)

    candidates = {}

    total_results = 0
    successful_searches = 0

    for location in LOCATIONS:

        print(f"\nSearching near {location['name']}...")

        try:

            stations = search_stations(location)

            successful_searches += 1
            total_results += len(stations)

            print("Stations found:", len(stations))

            for station in stations:

                poi = station.get("poi") or {}

                sources = station.get("dataSources") or {}

                availability = (
                    sources.get("chargingAvailability") or {}
                )

                availability_id = availability.get("id")

                if availability_id:

                    candidates[availability_id] = {
                        "station_name": poi.get("name"),
                        "location": location["name"],
                        "availability_id": availability_id
                    }

        except requests.HTTPError as error:

            print(
                "Search failed:",
                error.response.status_code
            )

        except (requests.RequestException, ValueError) as error:

            print("Search failed:", type(error).__name__)

    print("\n" + "=" * 60)
    print("SEARCH SUMMARY")
    print("=" * 60)

    print("Successful searches:", successful_searches)
    print("Station results:", total_results)

    print(
        "Unique availability IDs found:",
        len(candidates)
    )

    if not candidates:

        print(
            "No charging availability IDs returned."
        )

        print(
            "Live availability coverage remains unverified."
        )

        return

    # Test up to five unique charging stations
    successful_tests = 0
    usable_tests = 0

    for station in list(candidates.values())[:5]:

        print("\n" + "-" * 60)

        print("Station:", station["station_name"])
        print("Location:", station["location"])

        try:

            data = check_availability(
                station["availability_id"]
            )

            connectors = data.get("connectors") or []

            successful_tests += 1

            if not connectors:

                print("No connector information returned.")

                continue

            has_status = False

            for connector in connectors:

                availability = (
                    connector.get("availability") or {}
                )

                current = (
                    availability.get("current") or {}
                )

                print("\nConnector:", connector.get("type"))
                print("Total:", connector.get("total"))

                print("Current availability:")

                print(
                    json.dumps(current, indent=4)
                )

                if current:
                    has_status = True

            if has_status:
                usable_tests += 1

        except requests.HTTPError as error:

            print(
                "Availability request failed:",
                error.response.status_code
            )

        except (requests.RequestException, ValueError) as error:

            print(
                "Request failed:",
                type(error).__name__
            )

    print("\n" + "=" * 60)
    print("AVAILABILITY TEST SUMMARY")
    print("=" * 60)

    print("Successful API responses:", successful_tests)
    print("Stations with status data:", usable_tests)

    print(
        "Collected at:",
        datetime.now(timezone.utc).isoformat()
    )


if __name__ == "__main__":
    main()
