
import argparse
import pandas as pd

from database.connection import get_connection

from src.analytics.energy_consumption import (
    load_vehicle_profiles
)

from src.analytics.station_reachability import (
    simulate_journey,
    build_segments
)


def evaluate_remaining_journey(
    vehicle,
    target_soc,
    elevation,
    station_position_km,
    remaining_distance_km
):

    route_end = float(
        elevation["distance_along_route_km"].max()
    )

    if not 0 <= station_position_km <= route_end:
        raise ValueError("Invalid station position.")

    # Reverse the route profile so we can extract
    # the elevation between the station and Mumbai.
    reverse = elevation.iloc[::-1].copy()

    reverse["distance_along_route_km"] = (
        route_end - reverse["distance_along_route_km"]
    )

    reverse["adjusted_elevation_change_m"] = (
        reverse["smoothed_elevation_m"]
        .diff()
        .fillna(0)
    )

    reverse = reverse.reset_index(drop=True)

    segments = build_segments(
        elevation=reverse,
        station_position_km=(
            route_end - station_position_km
        ),
        driving_distance_km=remaining_distance_km,
        traffic_delay_minutes=0
    )

    # Restore the actual travel direction.
    segments = [
        {
            "distance_km": segment["distance_km"],
            "gain_m": segment["loss_m"],
            "loss_m": segment["gain_m"],
            "delay_minutes": segment["delay_minutes"]
        }
        for segment in reversed(segments)
    ]

    result = simulate_journey(
        vehicle,
        target_soc,
        segments
    )

    return {
        "remaining_distance_km": remaining_distance_km,
        "remaining_energy_required_kwh": result[
            "estimated_energy_kwh"
        ],
        "destination_soc_percent": result[
            "arrival_soc_percent"
        ],
        "destination_reachability": result[
            "reachability_status"
        ]
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--top",
        type=int,
        default=5
    )

    args = parser.parse_args()

    if args.top <= 0:
        raise ValueError("Top must be positive.")

    rankings = pd.read_csv(
        "data/processed/station_rankings_latest.csv"
    )

    if rankings.empty:
        print("No ranked charging stations available.")
        pd.DataFrame(columns=[
            "final_rank",
            "station_id",
            "station_name",
            "destination_soc_percent"
        ]).to_csv(
            "data/processed/final_recommendations.csv",
            index=False
        )
        return

    elevation = pd.read_csv(
        "data/processed/validated_elevation.csv"
    )

    route_id = int(elevation["route_id"].iloc[0])

    profiles = load_vehicle_profiles()

    connection = get_connection()

    try:

        query = """
            SELECT DISTINCT ON (d.station_id)
                d.station_id,
                d.remaining_distance_km,
                d.total_route_time_minutes,
                d.baseline_travel_time_minutes,
                c.position_along_route_km

            FROM public.station_detours d

            JOIN public.route_charging_candidates c
                ON d.station_id = c.station_id
                AND d.route_id = c.route_id

            WHERE d.route_id = %s

            ORDER BY
                d.station_id,
                d.collected_at DESC
        """

        detours = pd.read_sql_query(
            query,
            connection,
            params=(route_id,)
        )

        candidates = rankings.merge(
            detours,
            on="station_id",
            how="left"
        )

        recommendations = []
        rejected = []

        for _, row in candidates.iterrows():

            try:

                required = [
                    "remaining_distance_km",
                    "position_along_route_km",
                    "total_route_time_minutes",
                    "baseline_travel_time_minutes"
                ]

                if row[required].isna().any():
                    raise ValueError(
                        "Missing remaining journey data."
                    )

                vehicle = profiles[row["vehicle"]]

                result = evaluate_remaining_journey(
                    vehicle=vehicle,
                    target_soc=float(
                        row["target_soc_percent"]
                    ),
                    elevation=elevation,
                    station_position_km=float(
                        row["position_along_route_km"]
                    ),
                    remaining_distance_km=float(
                        row["remaining_distance_km"]
                    )
                )

                if result["destination_reachability"] != (
                    "WITHIN_RESERVE_MODEL"
                ):

                    rejected.append({
                        "station_id": row["station_id"],
                        "station_name": row["station_name"],
                        "reason": "Insufficient destination reserve"
                    })

                    continue

                total_journey_time = (
                    float(row["total_route_time_minutes"])
                    + float(row["queue_wait_minutes"])
                    + float(row["charging_time_minutes"])
                )

                additional_journey_time = (
                    total_journey_time
                    - float(row["baseline_travel_time_minutes"])
                )

                recommendations.append({
                    **row.to_dict(),
                    **result,
                    "route_id": route_id,
                    "total_journey_time_minutes": round(
                        total_journey_time, 2
                    ),
                    "additional_journey_time_minutes": round(
                        additional_journey_time, 2
                    ),
                    "recommendation_status": "DEMO_ONLY"
                })

            except ValueError as error:

                rejected.append({
                    "station_id": row["station_id"],
                    "station_name": row["station_name"],
                    "reason": str(error)
                })

        output = pd.DataFrame(recommendations)

        print("\nDYNAMIC RE-ROUTING ENGINE")
        print("=" * 60)
        print("Evaluated stations:", len(candidates))
        print("Eligible stations:", len(recommendations))
        print("Rejected stations:", len(rejected))

        if not output.empty:

            output = output.sort_values(
                [
                    "total_journey_time_minutes",
                    "destination_soc_percent"
                ],
                ascending=[True, False]
            ).reset_index(drop=True)

            output.insert(
                0,
                "final_rank",
                range(1, len(output) + 1)
            )

            columns = [
                "final_rank",
                "station_name",
                "arrival_soc_percent",
                "destination_soc_percent",
                "queue_wait_minutes",
                "charging_time_minutes",
                "total_journey_time_minutes"
            ]

            print("\nTOP ROUTE RECOMMENDATIONS")

            print(
                output[columns]
                .head(args.top)
                .to_string(index=False)
            )

            best = output.iloc[0]

            print("\nBEST DEMONSTRATION ROUTE")
            print("Station:", best["station_name"])

            print(
                "Destination battery:",
                best["destination_soc_percent"], "%"
            )

            print(
                "Total journey time:",
                best["total_journey_time_minutes"],
                "minutes"
            )

        else:

            output = pd.DataFrame(columns=[
                "final_rank",
                "station_id",
                "station_name",
                "destination_soc_percent"
            ])

            print("\nNo eligible single-stop route found.")

        output.to_csv(
            "data/processed/final_recommendations.csv",
            index=False
        )

        pd.DataFrame(
            rejected,
            columns=[
                "station_id",
                "station_name",
                "reason"
            ]
        ).to_csv(
            "data/processed/rerouting_rejected.csv",
            index=False
        )

        print("\nRe-routing analysis completed.")
        print("Results saved successfully.")
        print("Demonstration model only.")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
