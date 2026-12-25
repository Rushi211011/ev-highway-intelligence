import os
import json
import requests

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

from src.ingestion.dynamic_route import (
    calculate_route,
    select_location
)


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

SEARCH_URL = (
    "https://api.tomtom.com/search/2/"
    "searchAlongRoute/charging%20station.json"
)

MAX_DETOUR_SECONDS = 900
MAX_DISTANCE_KM = 5
MAX_RESULTS = 20


def convert_units(value, divisor):

    if value is None:
        return None

    return round(value / divisor, 2)


def discover_route_stations(route_points):

    if not API_KEY:
        raise RuntimeError("TomTom API key is missing.")

    if len(route_points) < 2:
        raise ValueError("Invalid route geometry.")

    points = [
        {
            "lat": point["latitude"],
            "lon": point["longitude"]
        }
        for point in route_points
    ]

    params = {
        "key": API_KEY,
        "categorySet": "7309",
        "maxDetourTime": MAX_DETOUR_SECONDS,
        "limit": MAX_RESULTS,
        "detourOffset": "true",
        "sortBy": "detourOffset",
        "spreadingMode": "plan"
    }

    payload = {
        "route": {
            "points": points
        }
    }

    try:

        response = requests.post(
            SEARCH_URL,
            params=params,
            json=payload,
            timeout=90
        )

        response.raise_for_status()

        data = response.json()

    except requests.HTTPError as error:

        raise RuntimeError(
            f"Station search returned HTTP "
            f"{error.response.status_code}."
        ) from None

    except (requests.RequestException, ValueError):

        raise RuntimeError(
            "Charging station search failed."
        ) from None

    results = data.get("results", [])

    stations = {}

    for result in results:

        poi = result.get("poi") or {}
        position = result.get("position") or {}
        address = result.get("address") or {}

        sources = result.get("dataSources") or {}

        availability = (
            sources.get("chargingAvailability") or {}
        )

        charging_park = result.get("chargingPark") or {}

        connectors = charging_park.get("connectors") or []

        station_id = result.get("id")
        availability_id = availability.get("id")

        latitude = position.get("lat")
        longitude = position.get("lon")

        if latitude is None or longitude is None:
            continue

        unique_id = availability_id or station_id

        if not unique_id:
            continue

        distance_from_route = convert_units(
            result.get("dist"), 1000
        )

        if (
            distance_from_route is not None
            and distance_from_route > MAX_DISTANCE_KM
        ):
            continue

        stations[unique_id] = {

            "tomtom_station_id": station_id,

            "availability_id": availability_id,

            "station_name": poi.get("name"),

            "latitude": latitude,
            "longitude": longitude,

            "address": address.get("freeformAddress"),

            "distance_from_route_km": distance_from_route,

            "corridor_distance_verified": (
                distance_from_route is not None
            ),

            "detour_distance_km": convert_units(
                result.get("detourDistance"), 1000
            ),

            "detour_time_minutes": convert_units(
                result.get("detourTime"), 60
            ),

            "distance_along_route_km": convert_units(
                result.get("detourOffset"), 1000
            ),

            "connectors": connectors,

            "availability_supported": bool(
                availability_id
            ),

            "source": "TomTom",

            "collected_at": datetime.now(
                timezone.utc
            ).isoformat()
        }

    final_stations = list(stations.values())

    final_stations.sort(
        key=lambda station: (
            station["distance_along_route_km"]
            if station["distance_along_route_km"] is not None
            else float("inf")
        )
    )

    return {

        "total_api_results": len(results),

        "total_stations": len(final_stations),

        "result_limit_reached": (
            len(results) >= MAX_RESULTS
        ),

        "availability_supported_count": sum(
            station["availability_supported"]
            for station in final_stations
        ),

        "stations": final_stations
    }


def main():

    print("=" * 60)
    print("DYNAMIC CHARGING STATION DISCOVERY")
    print("=" * 60)

    try:

        origin = select_location("departure")

        destination = select_location("destination")

        print("\nGenerating route...")

        route = calculate_route(
            origin,
            destination
        )

        print("Route distance:", route["distance_km"], "km")

        print("\nDiscovering charging stations...")

        result = discover_route_stations(
            route["route_points"]
        )

        print("\n" + "=" * 60)
        print("CHARGING STATION DISCOVERY COMPLETED")
        print("=" * 60)

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ))

    except (ValueError, RuntimeError, KeyError) as error:

        print("ERROR:", error)


if __name__ == "__main__":
    main()