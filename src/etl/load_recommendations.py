import hashlib
import math
import uuid

from pathlib import Path

import pandas as pd

from database.connection import get_connection


CSV_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "processed"
    / "final_recommendations.csv"
)


def valid_number(value, minimum=0, maximum=None):

    value = float(value)

    if not math.isfinite(value):
        raise ValueError("Invalid numeric value")

    if value < minimum:
        raise ValueError("Value below minimum")

    if maximum is not None and value > maximum:
        raise ValueError("Value above maximum")

    return value


def valid_id(value):

    number = valid_number(value, minimum=1)

    if not number.is_integer():
        raise ValueError("Invalid integer ID")

    return int(number)


def load_recommendations(cursor):

    df = pd.read_csv(CSV_PATH)

    if df.empty:
        raise ValueError("Recommendation dataset is empty")

    required_columns = [
        "route_id",
        "station_id",
        "vehicle",
        "final_rank",
        "starting_soc_percent",
        "arrival_soc_percent",
        "queue_wait_minutes",
        "detour_time_minutes",
        "charging_time_minutes",
        "energy_required_kwh",
        "total_journey_time_minutes",
        "destination_reachability",
        "recommendation_status",
        "data_freshness",
        "generated_at"
    ]

    missing = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    # Stable run ID for identical CSV content.

    fingerprint = hashlib.sha256(
        CSV_PATH.read_bytes()
    ).hexdigest()

    run_id = str(
        uuid.uuid5(uuid.NAMESPACE_URL, fingerprint)
    )

    if df["station_id"].duplicated().any():
        raise ValueError("Duplicate station IDs in dataset")

    if df["final_rank"].duplicated().any():
        raise ValueError("Duplicate recommendation ranks")

    inserted = 0
    skipped = 0

    print("\nRECOMMENDATION ETL")
    print("=" * 60)
    print("Source records:", len(df))
    print("Run ID:", run_id)

    for _, row in df.iterrows():

        station_id = valid_id(row["station_id"])
        route_id = valid_id(row["route_id"])
        rank = valid_id(row["final_rank"])

        # Validate vehicle mapping.

        cursor.execute(
            """
            SELECT vehicle_id
            FROM public.vehicle_profiles
            WHERE manufacturer = %s
            AND variant = %s;
            """,
            ("Generic", str(row["vehicle"]))
        )

        vehicle = cursor.fetchone()

        if vehicle is None:
            raise ValueError(
                f"Vehicle not found: {row['vehicle']}"
            )

        vehicle_id = vehicle[0]

        # Validate route.

        cursor.execute(
            """
            SELECT 1 FROM public.routes
            WHERE route_id = %s;
            """,
            (route_id,)
        )

        if cursor.fetchone() is None:
            raise ValueError(
                f"Route not found: {route_id}"
            )

        # Validate station.

        cursor.execute(
            """
            SELECT 1 FROM public.charging_stations
            WHERE station_id = %s;
            """,
            (station_id,)
        )

        if cursor.fetchone() is None:
            raise ValueError(
                f"Station not found: {station_id}"
            )

        starting_soc = valid_number(
            row["starting_soc_percent"], 0, 100
        )

        arrival_soc = valid_number(
            row["arrival_soc_percent"], 0, 100
        )

        queue_wait = valid_number(
            row["queue_wait_minutes"]
        )

        detour_time = valid_number(
            row["detour_time_minutes"]
        )

        charging_time = valid_number(
            row["charging_time_minutes"]
        )

        energy_required = valid_number(
            row["energy_required_kwh"]
        )

        total_journey = valid_number(
            row["total_journey_time_minutes"]
        )

        generated_at = pd.to_datetime(
            row["generated_at"],
            utc=True,
            errors="raise"
        ).to_pydatetime()

        reachable = (
            row["destination_reachability"]
            == "WITHIN_RESERVE_MODEL"
        )

        reason = (
            "DEMO_ONLY | "
            f"Original status: {row['recommendation_status']} | "
            f"Original freshness: {row['data_freshness']} | "
            "Historical snapshot; not valid for live driving."
        )

        cursor.execute(
            """
            INSERT INTO public.recommendations (
                recommendation_run_id,
                route_id,
                station_id,
                vehicle_id,
                current_soc_percent,
                estimated_arrival_soc_percent,
                estimated_wait_minutes,
                additional_travel_minutes,
                estimated_charging_minutes,
                estimated_energy_required_kwh,
                total_cost_score,
                recommendation_rank,
                is_reachable,
                recommendation_reason,
                generated_at
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            ON CONFLICT (
                recommendation_run_id,
                station_id
            )
            DO NOTHING
            RETURNING recommendation_id;
            """,
            (
                run_id,
                route_id,
                station_id,
                vehicle_id,
                starting_soc,
                arrival_soc,
                queue_wait,
                detour_time,
                charging_time,
                energy_required,
                total_journey,
                rank,
                reachable,
                reason,
                generated_at
            )
        )

        result = cursor.fetchone()

        if result:

            inserted += 1

            print(
                f"[PASS] Rank {rank} | "
                f"{row['station_name']} | "
                f"ID: {result[0]}"
            )

        else:

            skipped += 1

            print(
                f"[SKIP] Existing station: {station_id}"
            )

    return {
        "run_id": run_id,
        "records_processed": len(df),
        "records_inserted": inserted,
        "duplicates_skipped": skipped
    }


def main():

    connection = get_connection()

    try:

        connection.autocommit = False

        with connection.cursor() as cursor:

            first_run = load_recommendations(cursor)

            print("\nFIRST RUN")
            print(first_run)

            # Repeat inside the same transaction
            # to test duplicate prevention.

            second_run = load_recommendations(cursor)

            print("\nSECOND RUN")
            print(second_run)

            if second_run["records_inserted"] != 0:
                raise RuntimeError(
                    "Duplicate prevention test failed"
                )

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM public.recommendations
                WHERE recommendation_run_id = %s;
                """,
                (first_run["run_id"],)
            )

            count = cursor.fetchone()[0]

            if count != first_run["records_processed"]:
                raise RuntimeError(
                    "Recommendation count mismatch"
                )

            print("\n" + "=" * 60)
            print("RECOMMENDATION ETL SUMMARY")
            print("=" * 60)

            print(
                "Records processed:",
                first_run["records_processed"]
            )

            print(
                "Records inserted:",
                first_run["records_inserted"]
            )

            print(
                "Duplicate inserts:",
                second_run["records_inserted"]
            )

            print("Records in transaction:", count)
            print("[PASS] Foreign key validation")
            print("[PASS] Duplicate prevention")
            print("[PASS] Record count validation")

    except Exception as error:

        print("\nETL FAILED:", error)
        raise

    finally:

        connection.rollback()
        connection.close()

        print("\nTransaction rolled back.")
        print("Database connection closed.")

    print("\nDRY RUN COMPLETED SUCCESSFULLY")
    print("No records permanently saved.")


if __name__ == "__main__":
    main()