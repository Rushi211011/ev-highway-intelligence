
import json
import pandas as pd

from pathlib import Path
from shapely.geometry import Point, LineString
from shapely.ops import transform
from pyproj import Transformer

BASE_DIR = Path(__file__).resolve().parents[2]

PROCESSED_DIR = BASE_DIR / "data" / "processed"

ROUTE_FILE = PROCESSED_DIR / "route_data_latest.json"

STATIONS_FILE = (
    PROCESSED_DIR / "charger_availability_latest.csv"
)

OUTPUT_FILE = (
    PROCESSED_DIR / "route_charging_candidates.csv"
)

MAX_DISTANCE_KM = 5

# Convert latitude and longitude to metric coordinates
# UTM Zone 43N is suitable for the Pune-Mumbai region.

transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32643",
    always_xy=True
)


def main():

    print("=" * 60)
    print("CHARGING STATION PROXIMITY ANALYSIS")
    print("=" * 60)

    if not ROUTE_FILE.exists():
        raise SystemExit("Route dataset not found.")

    if not STATIONS_FILE.exists():
        raise SystemExit("Charger availability dataset not found.")

    # Load driving route

    with open(ROUTE_FILE, "r") as file:
        route_data = json.load(file)

    route_points = route_data.get("route_points", [])

    if len(route_points) < 2:
        raise SystemExit("Insufficient route coordinates.")

    route_line = LineString([
        (point["longitude"], point["latitude"])
        for point in route_points
    ])

    route_metric = transform(
        transformer.transform,
        route_line
    )

    print("Route coordinates:", len(route_points))

    print(
        "Route distance:",
        route_data["distance_km"],
        "km"
    )

    # Load charger availability dataset

    df = pd.read_csv(STATIONS_FILE)

    print("Total connector records:", len(df))

    df["latitude"] = pd.to_numeric(
        df["latitude"], errors="coerce"
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"], errors="coerce"
    )

    df = df.dropna(
        subset=[
            "latitude",
            "longitude",
            "availability_id"
        ]
    )

    df = df[
        df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
    ]

    stations = df.drop_duplicates(
        subset=["availability_id"]
    ).copy()

    print("Unique valid stations:", len(stations))

    results = []

    for _, station in stations.iterrows():

        station_point = Point(
            station["longitude"],
            station["latitude"]
        )

        station_metric = transform(
            transformer.transform,
            station_point
        )

        distance_km = (
            route_metric.distance(station_metric) / 1000
        )

        position_km = (
            route_metric.project(station_metric) / 1000
        )

        if distance_km <= MAX_DISTANCE_KM:

            results.append({

                "availability_id": station["availability_id"],

                "station_name": station["station_name"],

                "latitude": station["latitude"],

                "longitude": station["longitude"],

                "address": station.get("address"),

                "search_location": station.get(
                    "search_location"
                ),

                "distance_from_route_km": round(
                    distance_km, 3
                ),

                "position_along_route_km": round(
                    position_km, 3
                )
            })

    if not results:
        raise SystemExit(
            "No stations found within the search corridor."
        )

    candidates = pd.DataFrame(results)

    candidates = candidates.sort_values(
        "distance_from_route_km"
    )

    candidates.to_csv(
        OUTPUT_FILE,
        index=False
    )

    print("\n" + "=" * 60)
    print("PROXIMITY ANALYSIS SUMMARY")
    print("=" * 60)

    print("Unique stations analysed:", len(stations))

    print("Search radius:", MAX_DISTANCE_KM, "km")

    print("Candidate stations:", len(candidates))

    print(
        "Excluded stations:",
        len(stations) - len(candidates)
    )

    print("\nTOP 10 NEAREST STATIONS")

    print(
        candidates[
            [
                "station_name",
                "distance_from_route_km",
                "position_along_route_km"
            ]
        ].head(10).to_string(index=False)
    )

    print("\nOutput file:", OUTPUT_FILE)

    print("=" * 60)
    print("PROXIMITY ANALYSIS COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
