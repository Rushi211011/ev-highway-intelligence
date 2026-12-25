
import os
import json
import requests

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

if not API_KEY:
    raise SystemExit("ERROR: TomTom API key missing.")

# Starting and destination coordinates
PUNE = (18.5204, 73.8567)
MUMBAI = (19.0760, 72.8777)

ROUTE_URL = (
    "https://api.tomtom.com/routing/1/"
    f"calculateRoute/"
    f"{PUNE[0]},{PUNE[1]}:"
    f"{MUMBAI[0]},{MUMBAI[1]}/json"
)

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def main():

    params = {
        "key": API_KEY,
        "traffic": "true",
        "travelMode": "car",
        "routeType": "fastest",
        "departAt": "now",
        "routeRepresentation": "polyline",
        "computeTravelTimeFor": "all"
    }

    print("=" * 60)
    print("PUNE-MUMBAI ROUTING API TEST")
    print("=" * 60)

    try:

        response = requests.get(
            ROUTE_URL,
            params=params,
            timeout=60
        )

        print("HTTP Status Code:", response.status_code)

        response.raise_for_status()

        data = response.json()

    except requests.HTTPError as error:

        print("HTTP error:", error.response.status_code)
        return

    except (requests.RequestException, ValueError) as error:

        print("Request failed:", type(error).__name__)
        return

    routes = data.get("routes", [])

    if not routes:

        print("No route returned.")
        return

    route = routes[0]

    summary = route.get("summary", {})

    distance_km = (
        summary.get("lengthInMeters", 0) / 1000
    )

    travel_time_min = (
        summary.get("travelTimeInSeconds", 0) / 60
    )

    traffic_delay_min = (
        summary.get("trafficDelayInSeconds", 0) / 60
    )

    no_traffic_time = summary.get(
        "noTrafficTravelTimeInSeconds"
    )

    if no_traffic_time is not None:
        no_traffic_time = round(no_traffic_time / 60, 2)

    route_points = []

    for leg in route.get("legs", []):

        for point in leg.get("points", []):

            route_points.append({
                "latitude": point["latitude"],
                "longitude": point["longitude"]
            })

    collected_at = datetime.now(timezone.utc)

    timestamp = collected_at.strftime(
        "%Y%m%d_%H%M%S"
    )

    print("\nAPI connection successful!")

    print("\nROUTE SUMMARY")
    print("-" * 50)

    print("Origin: Pune")
    print("Destination: Mumbai")

    print(
        "Total distance:",
        round(distance_km, 2),
        "km"
    )

    print(
        "Estimated travel time:",
        round(travel_time_min, 2),
        "minutes"
    )

    print(
        "Traffic delay:",
        round(traffic_delay_min, 2),
        "minutes"
    )

    print(
        "Travel time without traffic:",
        no_traffic_time,
        "minutes"
    )

    print(
        "Route coordinates:",
        len(route_points)
    )

    print(
        "Departure time:",
        summary.get("departureTime")
    )

    print(
        "Estimated arrival time:",
        summary.get("arrivalTime")
    )

    raw_file = RAW_DIR / (
        f"routing_data_{timestamp}.json"
    )

    with open(raw_file, "w", encoding="utf-8") as file:

        json.dump(data, file, indent=4)

    processed_data = {
        "origin": "Pune",
        "destination": "Mumbai",
        "distance_km": round(distance_km, 2),
        "travel_time_minutes": round(travel_time_min, 2),
        "traffic_delay_minutes": round(traffic_delay_min, 2),
        "no_traffic_time_minutes": no_traffic_time,
        "total_route_points": len(route_points),
        "departure_time": summary.get("departureTime"),
        "arrival_time": summary.get("arrivalTime"),
        "collected_at": collected_at.isoformat(),
        "source": "TomTom",
        "route_points": route_points
    }

    processed_file = (
        PROCESSED_DIR / "route_data_latest.json"
    )

    with open(
        processed_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            processed_data,
            file,
            indent=4
        )

    print("\nRaw file:", raw_file)
    print("Processed file:", processed_file)

    print("\n" + "=" * 60)
    print("ROUTING API TEST COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
