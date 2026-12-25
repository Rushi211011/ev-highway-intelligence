import os
import json
import math
import requests

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

from src.ingestion.geocoding import search_locations


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

ROUTING_URL = (
    "https://api.tomtom.com/routing/1/calculateRoute"
)


def calculate_route(
    origin: dict,
    destination: dict,
    departure_time: str = "now"
):

    if not API_KEY:
        raise RuntimeError("TomTom API key is missing.")

    origin_lat = float(origin["latitude"])
    origin_lon = float(origin["longitude"])

    destination_lat = float(destination["latitude"])
    destination_lon = float(destination["longitude"])

    for lat, lon in [
        (origin_lat, origin_lon),
        (destination_lat, destination_lon)
    ]:
        if not (
            math.isfinite(lat)
            and math.isfinite(lon)
            and -90 <= lat <= 90
            and -180 <= lon <= 180
        ):
            raise ValueError("Invalid location coordinates.")

    if (origin_lat, origin_lon) == (
        destination_lat, destination_lon
    ):
        raise ValueError(
            "Departure and destination must be different."
        )

    url = (
        f"{ROUTING_URL}/"
        f"{origin_lat},{origin_lon}:"
        f"{destination_lat},{destination_lon}/json"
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

    try:
        response = requests.get(
            url,
            params=params,
            timeout=60
        )

        response.raise_for_status()
        data = response.json()

    except requests.HTTPError as error:
        raise RuntimeError(
            f"Routing API returned HTTP "
            f"{error.response.status_code}."
        ) from None

    except (requests.RequestException, ValueError):
        raise RuntimeError(
            "Routing API request failed."
        ) from None

    routes = data.get("routes", [])

    if not routes:
        raise RuntimeError("No driving route found.")

    route = routes[0]
    summary = route.get("summary", {})

    route_points = []

    for leg in route.get("legs", []):
        for point in leg.get("points", []):

            route_points.append({
                "latitude": point["latitude"],
                "longitude": point["longitude"]
            })

    if not route_points:
        raise RuntimeError("Route geometry is unavailable.")

    no_traffic_time = summary.get(
        "noTrafficTravelTimeInSeconds"
    )

    traffic_delay = summary.get("trafficDelayInSeconds")

    return {
        "origin": origin["location_name"],
        "destination": destination["location_name"],

        "distance_km": round(
            summary["lengthInMeters"] / 1000, 2
        ),

        "travel_time_minutes": round(
            summary["travelTimeInSeconds"] / 60, 2
        ),

        "traffic_delay_minutes": (
            round(traffic_delay / 60, 2)
            if traffic_delay is not None
            else None
        ),

        "no_traffic_time_minutes": (
            round(no_traffic_time / 60, 2)
            if no_traffic_time is not None
            else None
        ),

        "total_route_points": len(route_points),

        "departure_time": summary.get("departureTime"),
        "arrival_time": summary.get("arrivalTime"),

        "collected_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source": "TomTom",
        "route_points": route_points
    }


def select_location(label):

    query = input(f"\nEnter {label} location: ")

    locations = search_locations(query)

    if not locations:
        raise ValueError("No matching locations found.")

    print(f"\nSelect your {label}:")

    for index, location in enumerate(locations, start=1):

        print(
            f"{index}. {location['location_name']} "
            f"({location['latitude']:.4f}, "
            f"{location['longitude']:.4f})"
        )

    choice = int(input("\nEnter location number: "))

    if not 1 <= choice <= len(locations):
        raise ValueError("Invalid location selection.")

    return locations[choice - 1]


def main():

    print("=" * 60)
    print("EV HIGHWAY INTELLIGENCE")
    print("DYNAMIC ROUTE GENERATION")
    print("=" * 60)

    try:
        origin = select_location("departure")

        destination = select_location("destination")

        print("\nCalculating route...")

        result = calculate_route(origin, destination)

        summary = {
            key: value
            for key, value in result.items()
            if key != "route_points"
        }

        print("\n" + "=" * 60)
        print("ROUTE GENERATED SUCCESSFULLY")
        print("=" * 60)

        print(json.dumps(
            summary,
            indent=4,
            ensure_ascii=False
        ))

    except (ValueError, RuntimeError, KeyError) as error:
        print("ERROR:", error)


if __name__ == "__main__":
    main()