import json
import time
import math
import requests
import numpy as np
from datetime import datetime, timezone

from src.ingestion.dynamic_route import (
    calculate_route,
    select_location
)

from src.ingestion.fetch_elevation_data import (
    sample_route,
    fetch_elevation,
    classify_gradient,
    BATCH_SIZE
)


SOURCE = "Open-Meteo / Copernicus DEM"
def json_converter(value):

    if isinstance(value, np.generic):
        return value.item()

    raise TypeError(
        f"Unsupported JSON type: {type(value).__name__}"
    )

def calculate_dynamic_elevation(route):

    route_points = route.get("route_points", [])

    if len(route_points) < 2:
        raise ValueError(
            "Insufficient route coordinates."
        )

    print(
        "\nOriginal route coordinates:",
        len(route_points)
    )

    sampled_points = sample_route(route_points)

    print(
        "Sampled route coordinates:",
        len(sampled_points)
    )

    records = []

    collected_at = datetime.now(
        timezone.utc
    ).isoformat()

    total_batches = math.ceil(
        len(sampled_points) / BATCH_SIZE
    )

    # Fetch elevation in batches

    for start in range(
        0,
        len(sampled_points),
        BATCH_SIZE
    ):

        batch = sampled_points[
            start:start + BATCH_SIZE
        ]

        batch_number = start // BATCH_SIZE + 1

        print(
            f"\nFetching elevation batch "
            f"{batch_number}/{total_batches}"
        )

        try:

            data = fetch_elevation(batch)

        except requests.HTTPError as error:

            raise RuntimeError(
                f"Elevation API returned HTTP "
                f"{error.response.status_code}"
            ) from None

        except requests.RequestException:

            raise RuntimeError(
                "Elevation API request failed."
            ) from None

        elevations = data["elevation"]

        for point, elevation in zip(
            batch,
            elevations
        ):

            if elevation is None:
                raise ValueError(
                    "Missing elevation value."
                )

            elevation = float(elevation)

            if not math.isfinite(elevation):
                raise ValueError(
                    "Invalid elevation value."
                )

            records.append({

                **point,

                "elevation_m": elevation,

                "source": SOURCE,

                "collected_at": collected_at
            })

        print(
            "Elevation records received:",
            len(elevations)
        )

        if batch_number < total_batches:
            time.sleep(1)

    # Calculate terrain metrics

    cumulative_gain = 0.0
    cumulative_loss = 0.0

    for index, record in enumerate(records):

        if index == 0:

            segment_distance = 0.0
            elevation_change = 0.0
            gradient = None
            terrain = "Starting point"

        else:

            previous = records[index - 1]

            segment_distance = (

                record["distance_along_route_km"]

                - previous["distance_along_route_km"]

            ) * 1000

            elevation_change = (

                record["elevation_m"]

                - previous["elevation_m"]
            )

            if segment_distance <= 0:

                raise ValueError(
                    "Invalid sampled segment distance."
                )

            gradient = (
                elevation_change
                / segment_distance
            ) * 100

            terrain = classify_gradient(gradient)

        elevation_gain = max(
            elevation_change, 0
        )

        elevation_loss = max(
            -elevation_change, 0
        )

        cumulative_gain += elevation_gain

        cumulative_loss += elevation_loss

        record.update({

            "segment_distance_m": round(
                segment_distance, 2
            ),

            "elevation_change_m": round(
                elevation_change, 2
            ),

            "gradient_percent": (
                round(gradient, 3)
                if gradient is not None
                else None
            ),

            "terrain_type": terrain,

            "elevation_gain_m": round(
                elevation_gain, 2
            ),

            "elevation_loss_m": round(
                elevation_loss, 2
            ),

            "cumulative_gain_m": round(
                cumulative_gain, 2
            ),

            "cumulative_loss_m": round(
                cumulative_loss, 2
            ),

            "gradient_quality_warning": (
                abs(gradient) > 15
                if gradient is not None
                else False
            )
        })

    elevations = [

        record["elevation_m"]

        for record in records
    ]

    gradients = [

        record["gradient_percent"]

        for record in records

        if record["gradient_percent"] is not None
    ]

    terrain_distribution = {}

    for record in records:

        terrain = record["terrain_type"]

        terrain_distribution[terrain] = (
            terrain_distribution.get(terrain, 0) + 1
        )

    # Generate elevation summary

    summary = {

        "origin": route["origin"],

        "destination": route["destination"],

        "route_distance_km": route["distance_km"],

        "sampled_distance_km": round(
            records[-1]["distance_along_route_km"], 2
        ),

        "original_route_points": len(route_points),

        "total_sampled_points": len(records),

        "starting_elevation_m": elevations[0],

        "ending_elevation_m": elevations[-1],

        "highest_elevation_m": max(elevations),

        "lowest_elevation_m": min(elevations),

        "average_elevation_m": round(
            sum(elevations) / len(elevations), 2
        ),

        "total_elevation_gain_m": round(
            cumulative_gain, 2
        ),

        "total_elevation_loss_m": round(
            cumulative_loss, 2
        ),

        "maximum_uphill_gradient_percent": max(
            [0.0] + gradients
        ),

        "maximum_downhill_gradient_percent": min(
            [0.0] + gradients
        ),

        "terrain_distribution": terrain_distribution,

        "gradient_warning_count": sum(
            record["gradient_quality_warning"]
            for record in records
        ),

        "source": SOURCE,

        "source_route_collected_at": route.get(
            "collected_at"
        ),

        "collected_at": collected_at
    }

    return {

        "summary": summary,

        "points": records
    }


def main():

    print("=" * 60)
    print("EV HIGHWAY INTELLIGENCE")
    print("DYNAMIC ELEVATION ANALYSIS")
    print("=" * 60)

    try:

        origin = select_location("departure")

        destination = select_location("destination")

        print("\nGenerating dynamic route...")

        route = calculate_route(
            origin,
            destination
        )

        print("\nCollecting elevation data...")

        result = calculate_dynamic_elevation(route)

        print("\n" + "=" * 60)
        print("DYNAMIC ELEVATION SUMMARY")
        print("=" * 60)

        print(json.dumps(
    result["summary"],
    indent=4,
    ensure_ascii=False,
    allow_nan=False,
    default=json_converter
))

        print("\nFIRST 5 ELEVATION POINTS")
        print("-" * 60)

        print(json.dumps(
    result["points"][:5],
    indent=4,
    allow_nan=False,
    default=json_converter
))

        print("\n" + "=" * 60)
        print("DYNAMIC ELEVATION ANALYSIS COMPLETED")
        print("=" * 60)

    except (
        ValueError,
        RuntimeError,
        KeyError,
        TypeError
    ) as error:

        print("ERROR:", error)


if __name__ == "__main__":
    main()