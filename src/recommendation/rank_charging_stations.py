
import argparse
from datetime import datetime, timezone

import pandas as pd

from database.connection import get_connection

from src.analytics.energy_consumption import (
    load_vehicle_profiles
)

from src.analytics.effective_waiting_time import (
    calculate_charging_time,
    calculate_effective_waiting_time
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--target-soc",
        type=float,
        default=80
    )

    parser.add_argument(
        "--max-age-minutes",
        type=float,
        default=15
    )

    parser.add_argument(
        "--assumed-power",
        type=float,
        default=None
    )

    parser.add_argument(
        "--allow-stale",
        action="store_true"
    )

    args = parser.parse_args()

    if not 0 < args.target_soc <= 100:
        raise ValueError("Invalid target SOC.")

    if args.max_age_minutes <= 0:
        raise ValueError("Invalid freshness threshold.")

    if (
        args.assumed_power is not None
        and args.assumed_power <= 0
    ):
        raise ValueError("Invalid assumed charging power.")

    profiles = load_vehicle_profiles()

    reachability = pd.read_csv(
        "data/processed/station_reachability_latest.csv"
    )

    if reachability.empty:
        raise ValueError("No reachability records found.")

    vehicle_key = reachability["vehicle"].iloc[0]
    vehicle = profiles[vehicle_key]

    connection = get_connection()

    try:

        query = """
            SELECT DISTINCT ON (
                a.station_id,
                a.connector_type
            )
                a.station_id,
                s.station_name,
                a.connector_type,
                a.available,
                a.occupied,
                a.reserved,
                a.unknown,
                a.out_of_service,
                a.charger_status,
                a.collected_at,
                q.estimated_wait_minutes,
                q.lower_wait_minutes,
                q.upper_wait_minutes,
                q.confidence_level

            FROM public.charger_availability a

            JOIN public.charging_stations s
                ON a.station_id = s.station_id

            LEFT JOIN public.queue_estimates q
                ON a.observation_id = q.observation_id

            ORDER BY
                a.station_id,
                a.connector_type,
                a.collected_at DESC,
                q.estimated_at DESC NULLS LAST
        """

        availability = pd.read_sql_query(
            query,
            connection
        )

        availability["collected_at"] = pd.to_datetime(
            availability["collected_at"],
            utc=True
        )

        candidates = reachability.merge(
            availability,
            on="station_id",
            how="left"
        )

        ranked = []
        rejected = []

        now = datetime.now(timezone.utc)

        for _, row in candidates.iterrows():

            station_id = row["station_id"]
            reason = None

            if (
                row["reachability_status"]
                != "WITHIN_RESERVE_MODEL"
            ):
                reason = "Insufficient battery reserve"

            elif pd.isna(row["connector_type"]):
                reason = "Missing availability data"

            elif row["connector_type"] not in vehicle[
                "compatible_connectors"
            ]:
                reason = "Incompatible connector"

            elif row["charger_status"] not in [
                "Available", "Busy"
            ]:
                reason = "Unavailable or unknown status"

            elif pd.isna(row["estimated_wait_minutes"]):
                reason = "Unknown queue duration"

            elif pd.isna(row["collected_at"]):
                reason = "Missing observation timestamp"

            if reason:

                rejected.append({
                    "station_id": station_id,
                    "reason": reason
                })

                continue

            age_minutes = (
                now - row["collected_at"]
            ).total_seconds() / 60

            if age_minutes < 0:

                rejected.append({
                    "station_id": station_id,
                    "reason": "Invalid future timestamp"
                })

                continue

            is_stale = age_minutes > args.max_age_minutes

            if is_stale and not args.allow_stale:

                rejected.append({
                    "station_id": station_id,
                    "reason": "Stale availability snapshot"
                })

                continue

            # Charging power is not yet verified for
            # our TomTom charging station candidates.
            if args.assumed_power is None:

                rejected.append({
                    "station_id": station_id,
                    "reason": "Verified charging power unavailable"
                })

                continue

            try:

                if args.target_soc <= row["arrival_soc_percent"]:
                    raise ValueError(
                        "Target SOC already reached"
                    )

                charging = calculate_charging_time(
                    battery_capacity_kwh=vehicle[
                        "battery_capacity_kwh"
                    ],
                    arrival_soc=float(
                        row["arrival_soc_percent"]
                    ),
                    target_soc=args.target_soc,
                    charger_power_kw=args.assumed_power,
                    vehicle_max_power_kw=vehicle[
                        "max_charging_power_kw"
                    ]
                )

                timing = calculate_effective_waiting_time(
                    drive_time_minutes=float(
                        row["time_to_station_minutes"]
                    ),
                    detour_time_minutes=max(
                        0,
                        float(row["additional_time_minutes"])
                    ),
                    queue_wait_minutes=float(
                        row["estimated_wait_minutes"]
                    ),
                    charging_time_minutes=charging[
                        "charging_time_minutes"
                    ]
                )

                ranked.append({
                    "station_id": station_id,
                    "station_name": row["station_name"],
                    "connector_type": row["connector_type"],
                    "vehicle": vehicle_key,
                    "starting_soc_percent": row[
                        "starting_soc_percent"
                    ],
                    "arrival_soc_percent": row[
                        "arrival_soc_percent"
                    ],
                    "distance_to_station_km": row[
                        "distance_to_station_km"
                    ],
                    "estimated_energy_kwh": row[
                        "estimated_energy_kwh"
                    ],
                    "available_connectors": row["available"],
                    "occupied_connectors": row["occupied"],
                    "charger_status": row["charger_status"],
                    "assumed_charger_power_kw": args.assumed_power,
                    "target_soc_percent": args.target_soc,
                    "observation_age_minutes": round(
                        age_minutes, 2
                    ),
                    "data_freshness": (
                        "STALE" if is_stale else "RECENT"
                    ),
                    "queue_confidence": row["confidence_level"],
                    **charging,
                    **timing,
                    "recommendation_type": "DEMO_ONLY",
                    "generated_at": now.isoformat()
                })

            except ValueError as error:

                rejected.append({
                    "station_id": station_id,
                    "reason": str(error)
                })

        output = pd.DataFrame(ranked)

        print("\nDYNAMIC CHARGING STATION RANKING")
        print("=" * 60)
        print("Vehicle:", vehicle["vehicle_name"])
        print(
            "Starting SOC:",
            reachability["starting_soc_percent"].iloc[0]
        )
        print("Target SOC:", args.target_soc)
        print("Candidate connector records:", len(candidates))
        print("Eligible connector records:", len(ranked))
        print("Rejected connector records:", len(rejected))

        if not output.empty:

            output = output.sort_values(
                [
                    "effective_waiting_time_minutes",
                    "arrival_soc_percent"
                ],
                ascending=[True, False]
            )

            # Keep the best eligible connector per station.
            output = output.drop_duplicates(
                subset=["station_id"]
            ).reset_index(drop=True)

            output.insert(
                0,
                "rank",
                range(1, len(output) + 1)
            )

            print("\nTOP CHARGING STATIONS")

            columns = [
                "rank",
                "station_name",
                "arrival_soc_percent",
                "queue_wait_minutes",
                "charging_time_minutes",
                "effective_waiting_time_minutes"
            ]

            print(
                output[columns].head(10).to_string(index=False)
            )

            best = output.iloc[0]

            print("\nTOP DEMO CANDIDATE")
            print("Station:", best["station_name"])
            print(
                "Arrival battery:",
                best["arrival_soc_percent"], "%"
            )
            print(
                "Effective waiting time:",
                best["effective_waiting_time_minutes"],
                "minutes"
            )

        else:

            output = pd.DataFrame(columns=[
                "rank",
                "station_id",
                "station_name",
                "arrival_soc_percent",
                "effective_waiting_time_minutes"
            ])

            print("\nNo eligible charging stations found.")

        output.to_csv(
            "data/processed/station_rankings_latest.csv",
            index=False
        )

        rejected_df = pd.DataFrame(
            rejected,
            columns=["station_id", "reason"]
        )

        rejected_df.to_csv(
            "data/processed/ranking_rejected.csv",
            index=False
        )

        if not rejected_df.empty:

            print("\nREJECTION SUMMARY")

            print(
                rejected_df["reason"].value_counts()
            )

        print("\nRanking analysis completed.")
        print("Results saved successfully.")
        print("Prototype estimates only.")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
