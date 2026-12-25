import os
import json
import time
import requests

from pathlib import Path
from dotenv import load_dotenv

from src.ingestion.dynamic_route import (
    calculate_route,
    select_location
)

from src.ingestion.dynamic_charging_stations import (
    discover_route_stations
)


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

SEARCH_URL = (
    "https://api.tomtom.com/search/2/nearbySearch/.json"
)

SEARCH_RADIUS_METERS = 1000
MAX_LOOKUP_REQUESTS = 20


def find_availability_id(station):

    params = {
        "key": API_KEY,
        "lat": station["latitude"],
        "lon": station["longitude"],
        "radius": SEARCH_RADIUS_METERS,
        "categorySet": "7309",
        "limit": 30,
        "countrySet": "IN"
    }

    response = requests.get(
        SEARCH_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    expected_id = station.get("tomtom_station_id")

    for result in data.get("results", []):

        # Only accept an exact station ID match.
        if not expected_id or result.get("id") != expected_id:
            continue

        sources = result.get("dataSources") or {}

        availability = (
            sources.get("chargingAvailability") or {}
        )

        availability_id = availability.get("id")

        if availability_id:
            return availability_id

    return None


def enrich_availability_ids(stations):

    if not API_KEY:
        raise RuntimeError("TomTom API key is missing.")

    enriched_stations = []

    requests_made = 0
    rate_limited = False

    for original_station in stations:

        station = dict(original_station)

        station["availability_status"] = "Unknown"

        if station.get("availability_id"):

            station["availability_supported"] = True
            station["lookup_status"] = "Existing ID"

        elif rate_limited:

            station["lookup_status"] = "Rate limited"

        elif requests_made >= MAX_LOOKUP_REQUESTS:

            station["lookup_status"] = "Lookup limit reached"

        else:

            requests_made += 1

            try:

                availability_id = find_availability_id(
                    station
                )

                station["availability_id"] = availability_id

                station["availability_supported"] = bool(
                    availability_id
                )

                if availability_id:

                    station["lookup_status"] = "ID found"

                else:

                    station["lookup_status"] = (
                        "No matching availability ID"
                    )

            except requests.HTTPError as error:

                status = error.response.status_code

                station["lookup_status"] = (
                    f"HTTP {status}"
                )

                if status == 429:
                    rate_limited = True

            except (requests.RequestException, ValueError):

                station["lookup_status"] = (
                    "Lookup request failed"
                )

            time.sleep(1)

        enriched_stations.append(station)

        print(
            station.get("station_name"),
            "|",
            station.get("lookup_status")
        )

    return {

        "total_stations": len(enriched_stations),

        "lookup_requests": requests_made,

        "availability_supported_count": sum(
            bool(station.get("availability_id"))
            for station in enriched_stations
        ),

        "availability_unknown_count": sum(
            not station.get("availability_id")
            for station in enriched_stations
        ),

        "rate_limited": rate_limited,

        "stations": enriched_stations
    }


def main():

    print("=" * 60)
    print("DYNAMIC AVAILABILITY ID LOOKUP")
    print("=" * 60)

    try:

        origin = select_location("departure")

        destination = select_location("destination")

        print("\nGenerating route...")

        route = calculate_route(
            origin,
            destination
        )

        print("\nDiscovering charging stations...")

        discovery = discover_route_stations(
            route["route_points"]
        )

        print("\nLooking up availability identifiers...")

        result = enrich_availability_ids(
            discovery["stations"]
        )

        summary = {
            key: value
            for key, value in result.items()
            if key != "stations"
        }

        print("\n" + "=" * 60)
        print("AVAILABILITY LOOKUP COMPLETED")
        print("=" * 60)

        print(json.dumps(summary, indent=4))

    except (RuntimeError, ValueError, KeyError) as error:

        print("ERROR:", error)


if __name__ == "__main__":
    main()