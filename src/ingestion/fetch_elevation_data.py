
import json
import time
import requests
import numpy as np
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone
from shapely.geometry import LineString
from shapely.ops import transform
from pyproj import Transformer

BASE_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

ROUTE_FILE = PROCESSED_DIR / "route_data_latest.json"

API_URL = "https://api.open-meteo.com/v1/elevation"

SAMPLE_DISTANCE_METERS = 1000
BATCH_SIZE = 100

# Convert geographical coordinates into metres

to_metric = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32643",
    always_xy=True
)

to_geographic = Transformer.from_crs(
    "EPSG:32643",
    "EPSG:4326",
    always_xy=True
)


def sample_route(route_points):

    route_line = LineString([
        (point["longitude"], point["latitude"])
        for point in route_points
    ])

    route_metric = transform(
        to_metric.transform,
        route_line
    )

    total_distance = route_metric.length

    if total_distance <= 0:
        raise ValueError("Invalid route length.")

    distances = list(
        np.arange(
            0,
            total_distance,
            SAMPLE_DISTANCE_METERS
        )
    )

    # Avoid a very short final segment
    if len(distances) > 1:
        if total_distance - distances[-1] < 250:
            distances.pop()

    distances.append(total_distance)

    sampled_points = []

    for index, distance in enumerate(distances):

        point = route_metric.interpolate(distance)

        longitude, latitude = to_geographic.transform(
            point.x,
            point.y
        )

        sampled_points.append({

            "point_id": index + 1,

            "latitude": round(latitude, 6),

            "longitude": round(longitude, 6),

            "distance_along_route_km": round(
                distance / 1000, 6
            )
        })

    return sampled_points


def fetch_elevation(points):

    params = {

        "latitude": ",".join(
            str(point["latitude"])
            for point in points
        ),

        "longitude": ",".join(
            str(point["longitude"])
            for point in points
        )
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=60
    )

    print("HTTP Status Code:", response.status_code)

    response.raise_for_status()

    data = response.json()

    elevations = data.get("elevation", [])

    if len(elevations) != len(points):

        raise ValueError(
            "Elevation response count mismatch."
        )

    return data


def classify_gradient(gradient):

    if pd.isna(gradient):
        return "Starting point"

    if gradient >= 5:
        return "Steep uphill"

    if gradient >= 2:
        return "Uphill"

    if gradient <= -5:
        return "Steep downhill"

    if gradient <= -2:
        return "Downhill"

    return "Mostly flat"


def main():

    print("=" * 60)
    print("PUNE-MUMBAI ELEVATION DATA COLLECTION")
    print("=" * 60)

    if not ROUTE_FILE.exists():

        raise SystemExit(
            "Route dataset not found."
        )

    with open(ROUTE_FILE, encoding="utf-8") as file:

        route_data = json.load(file)

    route_points = route_data.get(
        "route_points", []
    )

    if len(route_points) < 2:

        raise SystemExit(
            "Insufficient route coordinates."
        )

    print(
        "Original route coordinates:",
        len(route_points)
    )

    sampled_points = sample_route(route_points)

    print(
        "Sampled route coordinates:",
        len(sampled_points)
    )

    print(
        "Sampling interval:",
        SAMPLE_DISTANCE_METERS,
        "metres"
    )

    records = []
    raw_records = []

    collected_at = datetime.now(timezone.utc)

    timestamp = collected_at.strftime(
        "%Y%m%d_%H%M%S"
    )

    for start in range(
        0,
        len(sampled_points),
        BATCH_SIZE
    ):

        batch = sampled_points[
            start:start + BATCH_SIZE
        ]

        print(
            f"\nFetching batch "
            f"{start // BATCH_SIZE + 1}..."
        )

        try:

            data = fetch_elevation(batch)

            elevations = data["elevation"]

            raw_records.append({

                "points": batch,

                "response": data
            })

            for point, elevation in zip(
                batch,
                elevations
            ):

                records.append({

                    **point,

                    "elevation_m": elevation,

                    "source": "Open-Meteo / Copernicus DEM",

                    "collected_at":
                        collected_at.isoformat()
                })

            print(
                "Elevation records received:",
                len(elevations)
            )

        except requests.HTTPError as error:

            raise SystemExit(
                f"HTTP error: "
                f"{error.response.status_code}"
            )

        except (
            requests.RequestException,
            ValueError
        ) as error:

            raise SystemExit(
                f"Collection failed: {error}"
            )

        time.sleep(1)

    raw_file = RAW_DIR / (
        f"elevation_data_{timestamp}.json"
    )

    with open(
        raw_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            raw_records,
            file,
            indent=4
        )

    df = pd.DataFrame(records)

    df["elevation_m"] = pd.to_numeric(
        df["elevation_m"],
        errors="coerce"
    )

    if not np.isfinite(df["elevation_m"]).all():

        raise SystemExit(
            "Missing or invalid elevation values. "
            "Raw results saved."
        )

    # Calculate distance between sampled points

    df["segment_distance_m"] = (
        df["distance_along_route_km"]
        .diff() * 1000
    )

    # Calculate elevation change

    df["elevation_change_m"] = (
        df["elevation_m"].diff()
    )

    # Calculate road gradient percentage

    df["gradient_percent"] = (

        df["elevation_change_m"]

        / df["segment_distance_m"]

        * 100
    )

    df["terrain_type"] = (
        df["gradient_percent"]
        .apply(classify_gradient)
    )

    # Positive elevation changes

    df["elevation_gain_m"] = (
        df["elevation_change_m"]
        .clip(lower=0)
        .fillna(0)
    )

    # Negative elevation changes

    df["elevation_loss_m"] = (
        -df["elevation_change_m"]
        .clip(upper=0)
        .fillna(0)
    )

    df["cumulative_gain_m"] = (
        df["elevation_gain_m"].cumsum()
    )

    df["cumulative_loss_m"] = (
        df["elevation_loss_m"].cumsum()
    )

    df["gradient_percent"] = (
        df["gradient_percent"].round(3)
    )

    output_file = PROCESSED_DIR / (
        f"route_elevation_{timestamp}.csv"
    )

    df.to_csv(
        output_file,
        index=False
    )

    df.to_csv(
        PROCESSED_DIR / "route_elevation_latest.csv",
        index=False
    )

    summary = {

        "total_sampled_points": len(df),

        "route_distance_km": round(
            float(
                df["distance_along_route_km"].iloc[-1]
            ), 2
        ),

        "starting_elevation_m": float(
            df["elevation_m"].iloc[0]
        ),

        "ending_elevation_m": float(
            df["elevation_m"].iloc[-1]
        ),

        "highest_elevation_m": float(
            df["elevation_m"].max()
        ),

        "lowest_elevation_m": float(
            df["elevation_m"].min()
        ),

        "total_elevation_gain_m": round(
            float(df["elevation_gain_m"].sum()), 2
        ),

        "total_elevation_loss_m": round(
            float(df["elevation_loss_m"].sum()), 2
        ),

        "maximum_uphill_gradient_percent": float(
            max(0, df["gradient_percent"].max())
        ),

        "maximum_downhill_gradient_percent": float(
            min(0, df["gradient_percent"].min())
        ),

        "collected_at": collected_at.isoformat(),

        "source": "Open-Meteo / Copernicus DEM",

        "source_route_collected_at":
            route_data.get("collected_at")
    }

    with open(

        PROCESSED_DIR / "elevation_summary.json",

        "w",

        encoding="utf-8"

    ) as file:

        json.dump(summary, file, indent=4)

    print("\n" + "=" * 60)
    print("ELEVATION COLLECTION SUMMARY")
    print("=" * 60)

    for key, value in summary.items():

        print(f"{key}: {value}")

    print("\nTERRAIN DISTRIBUTION")

    print(df["terrain_type"].value_counts())

    print("\nTOP 5 UPHILL SEGMENTS")

    print(

        df.sort_values(
            "gradient_percent",
            ascending=False
        )[
            [
                "distance_along_route_km",
                "elevation_m",
                "gradient_percent",
                "terrain_type"
            ]
        ].head(5).to_string(index=False)
    )

    print("\nRaw file:", raw_file)

    print("Processed file:", output_file)

    print("=" * 60)
    print("ELEVATION COLLECTION COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
