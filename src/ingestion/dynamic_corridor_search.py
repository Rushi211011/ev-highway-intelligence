import os
import json
import math
import time
import requests

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

from shapely.geometry import Point, LineString
from shapely.ops import transform
from pyproj import CRS, Transformer

from src.ingestion.dynamic_route import (
    calculate_route,
    select_location
)

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

SEARCH_URL = (
    "https://api.tomtom.com/search/2/"
    "nearbySearch/.json"
)

AVAILABILITY_URL = (
    "https://api.tomtom.com/search/2/"
    "chargingAvailability.json"
)

SEARCH_RADIUS_M = 15000
SAMPLE_INTERVAL_KM = 20
MAX_CORRIDOR_KM = 5
MAX_SEARCH_REQUESTS = 20
MAX_AVAILABILITY_REQUESTS = 5
REQUEST_DELAY = 1


def fetch_json(url, params):

    try:

        response = requests.get(
            url,
            params=params,
            timeout=30
        )

        response.raise_for_status()

        return response.json()

    except requests.HTTPError as error:

        raise RuntimeError(
            f"TomTom HTTP {error.response.status_code}"
        ) from None

    except (requests.RequestException, ValueError):

        raise RuntimeError(
            "TomTom request failed."
        ) from None


def build_route_geometry(route):

    points = route.get("route_points", [])

    if len(points) < 2:
        raise ValueError("Insufficient route points.")

    route_line = LineString([
        (
            point["longitude"],
            point["latitude"]
        )
        for point in points
    ])

    center = route_line.centroid

    local_crs = CRS.from_proj4(
        f"+proj=aeqd "
        f"+lat_0={center.y} "
        f"+lon_0={center.x} "
        "+datum=WGS84 +units=m +no_defs"
    )

    forward = Transformer.from_crs(
        "EPSG:4326",
        local_crs,
        always_xy=True
    )

    inverse = Transformer.from_crs(
        local_crs,
        "EPSG:4326",
        always_xy=True
    )

    metric_route = transform(
        forward.transform,
        route_line
    )

    return metric_route, forward, inverse


def sample_route(metric_route, inverse):

    length = metric_route.length

    if length <= 0:
        raise ValueError("Route length is zero.")

    required_samples = (
        math.ceil(
            length / (SAMPLE_INTERVAL_KM * 1000)
        ) + 1
    )

    sample_count = min(
        required_samples,
        MAX_SEARCH_REQUESTS
    )

    samples = []

    for index in range(sample_count):

        distance = (
            length * index / (sample_count - 1)
        )

        point = metric_route.interpolate(distance)

        lon, lat = inverse.transform(
            point.x,
            point.y
        )

        samples.append({
            "latitude": lat,
            "longitude": lon,
            "distance_along_route_km": round(
                distance / 1000, 2
            )
        })

    return samples


def search_nearby_stations(latitude, longitude):

    params = {
        "key": API_KEY,
        "lat": latitude,
        "lon": longitude,
        "radius": SEARCH_RADIUS_M,
        "categorySet": "7309",
        "limit": 30,
        "countrySet": "IN"
    }

    data = fetch_json(SEARCH_URL, params)

    return data.get("results", [])


def fetch_availability(availability_id):

    params = {
        "key": API_KEY,
        "chargingAvailability": availability_id
    }

    return fetch_json(
        AVAILABILITY_URL,
        params
    )


def discover_corridor_stations(route):

    if not API_KEY:
        raise RuntimeError("TomTom API key missing.")

    metric_route, forward, inverse = (
        build_route_geometry(route)
    )

    samples = sample_route(
        metric_route,
        inverse
    )

    stations = {}

    total_results = 0
    successful_searches = 0
    failed_searches = 0
    search_limit_hits = 0
    rate_limited = False

    print("\nRoute search points:", len(samples))

    print(
        "Projected route length:",
        round(metric_route.length / 1000, 2),
        "km"
    )

    for index, sample in enumerate(samples, start=1):

        print(
            f"\nSearch {index}/{len(samples)} | "
            f"Route position: "
            f"{sample['distance_along_route_km']} km"
        )

        try:

            results = search_nearby_stations(
                sample["latitude"],
                sample["longitude"]
            )

            successful_searches += 1
            total_results += len(results)

            if len(results) >= 30:
                search_limit_hits += 1

            print("Stations returned:", len(results))

        except RuntimeError as error:

            failed_searches += 1

            print("Search failed:", error)

            if "HTTP 429" in str(error):
                rate_limited = True
                break

            time.sleep(REQUEST_DELAY)
            continue

        for station in results:

            station_id = station.get("id")

            position = station.get("position") or {}

            latitude = position.get("lat")
            longitude = position.get("lon")

            if (
                not station_id
                or latitude is None
                or longitude is None
            ):
                continue

            if not (
                -90 <= latitude <= 90
                and -180 <= longitude <= 180
            ):
                continue

            poi = station.get("poi") or {}

            sources = station.get("dataSources") or {}

            availability = (
                sources.get("chargingAvailability")
                or {}
            )

            availability_id = availability.get("id")

            station_point = Point(
                longitude,
                latitude
            )

            metric_point = transform(
                forward.transform,
                station_point
            )

            distance_km = (
                metric_route.distance(metric_point)
                / 1000
            )

            if distance_km > MAX_CORRIDOR_KM:
                continue

            position_km = (
                metric_route.project(metric_point)
                / 1000
            )

            address = station.get("address") or {}

            charging_park = (
                station.get("chargingPark") or {}
            )

            record = {
                "tomtom_station_id": station_id,
                "availability_id": availability_id,
                "station_name": poi.get("name"),
                "latitude": latitude,
                "longitude": longitude,
                "address": address.get("freeformAddress"),
                "distance_from_route_km": round(
                    distance_km, 3
                ),
                "distance_along_route_km": round(
                    position_km, 3
                ),
                "connectors": (
                    charging_park.get("connectors")
                    or []
                ),
                "availability_supported": bool(
                    availability_id
                ),
                "availability_status": "Unknown",
                "source": "TomTom",
                "collected_at": datetime.now(
                    timezone.utc
                ).isoformat()
            }

            previous = stations.get(station_id)

            if previous is None or (
                availability_id
                and not previous["availability_id"]
            ):
                stations[station_id] = record

        time.sleep(REQUEST_DELAY)

    candidates = sorted(
        stations.values(),
        key=lambda station: (
            station["distance_along_route_km"]
        )
    )

    supported = [
        station
        for station in candidates
        if station["availability_id"]
    ]

    print("\nTesting live availability...")

    successful_availability = 0
    availability_requests = 0

    checked_ids = {}

    if not rate_limited:

        for station in supported:

            availability_id = station["availability_id"]

            if availability_id in checked_ids:

                station.update(
                    checked_ids[availability_id]
                )

                continue

            if (
                availability_requests
                >= MAX_AVAILABILITY_REQUESTS
            ):
                continue

            availability_requests += 1

            try:

                data = fetch_availability(
                    availability_id
                )

                connectors = data.get("connectors") or []

                status_groups = []

                for connector in connectors:

                    current = (
                        connector.get("availability")
                        or {}
                    ).get("current") or {}

                    if current:

                        status_groups.append({
                            "connector_type": (
                                connector.get("type")
                            ),
                            "total": connector.get("total"),
                            "current": current
                        })

                update = {
                    "availability_status": (
                        "Status received"
                        if status_groups
                        else "Unknown"
                    ),
                    "live_connector_status": status_groups,
                    "availability_collected_at": (
                        datetime.now(
                            timezone.utc
                        ).isoformat()
                    )
                }

                station.update(update)

                checked_ids[availability_id] = update

                if status_groups:
                    successful_availability += 1

                print(
                    station["station_name"],
                    "|",
                    station["availability_status"]
                )

            except RuntimeError as error:

                print(
                    station["station_name"],
                    "|",
                    error
                )

                if "HTTP 429" in str(error):
                    rate_limited = True
                    break

            time.sleep(REQUEST_DELAY)

    return {
        "origin": route["origin"],
        "destination": route["destination"],
        "route_distance_km": route["distance_km"],
        "search_points": len(samples),
        "successful_searches": successful_searches,
        "failed_searches": failed_searches,
        "search_limit_hits": search_limit_hits,
        "total_api_results": total_results,
        "unique_corridor_stations": len(candidates),
        "availability_supported_count": len(supported),
        "availability_unknown_count": (
            len(candidates) - len(supported)
        ),
        "availability_requests": availability_requests,
        "successful_live_availability": (
            successful_availability
        ),
        "rate_limited": rate_limited,
        "stations": candidates
    }


def main():

    print("=" * 60)
    print("DYNAMIC CORRIDOR CHARGING STATION SEARCH")
    print("=" * 60)

    try:

        origin = select_location("departure")

        destination = select_location("destination")

        print("\nGenerating dynamic route...")

        route = calculate_route(
            origin,
            destination
        )

        print("\nDiscovering corridor stations...")

        result = discover_corridor_stations(route)

        print("\n" + "=" * 60)
        print("CORRIDOR SEARCH SUMMARY")
        print("=" * 60)

        summary = {
            key: value
            for key, value in result.items()
            if key != "stations"
        }

        print(json.dumps(summary, indent=4))

        print("\nSTATIONS WITH AVAILABILITY IDs")
        print("-" * 60)

        for station in result["stations"]:

            if station["availability_supported"]:

                print(
                    station["station_name"],
                    "| Route position:",
                    station["distance_along_route_km"],
                    "km |",
                    station["availability_status"]
                )

        print("\nSEARCH COMPLETED")

    except (RuntimeError, ValueError, KeyError) as error:

        print("ERROR:", error)


if __name__ == "__main__":
    main()