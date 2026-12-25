
import argparse
import os

from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

from dotenv import load_dotenv

try:
    import psycopg as db
except ImportError:
    import psycopg2 as db


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_ROOT / ".env")

MAX_DATA_AGE_MINUTES = 15

SESSION_DURATIONS = {
    "IEC62196Type2CCS": 40,
    "IEC62196Type2CableAttached": 120,
    "IEC62196Type2Outlet": 120,
    "IEC60309AC1PhaseBlue": 180,
    "IEC60309AC3PhaseRed": 120,
    "IEC62196Type3": 120
}


def get_connection():

    return db.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5433")),
        dbname=os.getenv("DB_NAME", "ev_highway_db"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD")
    )


def estimate_wait(
    connector_type,
    total,
    available,
    occupied,
    reserved,
    unknown,
    out_of_service
):

    counts = [
        total,
        available,
        occupied,
        reserved,
        unknown,
        out_of_service
    ]

    if any(value is None for value in counts):
        return (
            None, None, None,
            "Incomplete connector data",
            "Unknown"
        )

    if any(value < 0 for value in counts):
        return (
            None, None, None,
            "Invalid connector counts",
            "Unknown"
        )

    if total != (
        available + occupied + reserved
        + unknown + out_of_service
    ):
        return (
            None, None, None,
            "Inconsistent connector counts",
            "Unknown"
        )

    if total == 0:
        return (
            None, None, None,
            "No connectors reported",
            "Unknown"
        )

    if out_of_service == total:
        return (
            None, None, None,
            "All connectors out of service",
            "Not applicable"
        )

    if available > 0:
        return (
            0.0, 0.0, 0.0,
            "Available at observation time",
            "Snapshot only"
        )

    if unknown > 0 or reserved > 0:
        return (
            None, None, None,
            "Unknown or reserved availability",
            "Unknown"
        )

    if occupied > 0:

        session = SESSION_DURATIONS.get(
            connector_type
        )

        if session is None:
            return (
                None, None, None,
                "Unsupported connector type",
                "Unknown"
            )

        estimated = session / (occupied + 1)

        lower = (session * 0.5) / (occupied + 1)

        upper = (session * 1.5) / (occupied + 1)

        return (
            round(estimated, 3),
            round(lower, 3),
            round(upper, 3),
            "Uniform residual session heuristic",
            "Low"
        )

    return (
        None, None, None,
        "Insufficient availability information",
        "Unknown"
    )


def run_model_tests():

    assert estimate_wait(
        "IEC62196Type2CCS",
        2, 1, 1, 0, 0, 0
    )[0] == 0

    assert estimate_wait(
        "IEC62196Type2CCS",
        1, 0, 1, 0, 0, 0
    )[0] == 20

    assert estimate_wait(
        "IEC62196Type2CCS",
        2, 0, 2, 0, 0, 0
    )[0] == 13.333

    assert estimate_wait(
        "IEC62196Type2CCS",
        2, 0, 0, 0, 0, 2
    )[0] is None

    assert estimate_wait(
        "IEC62196Type2CCS",
        2, 0, 0, 0, 2, 0
    )[0] is None

    assert estimate_wait(
        "IEC62196Type2CCS",
        1, 0, 0, 1, 0, 0
    )[0] is None

    assert estimate_wait(
        "IEC62196Type2CCS",
        2, 1, 0, 0, 0, 0
    )[0] is None

    print("[PASS] All 7 queue model tests passed")


def load_queue_estimates(cursor):
    """Use caller-owned transaction; never commit or roll back here."""
    cursor.execute("""
        SELECT DISTINCT ON (
            source,
            availability_id,
            connector_type
        )
            observation_id,
            station_id,
            connector_type,
            total_connectors,
            available,
            occupied,
            reserved,
            unknown,
            out_of_service,
            collected_at
        FROM public.charger_availability
        WHERE LOWER(source) = 'tomtom'
        ORDER BY
            source,
            availability_id,
            connector_type,
            collected_at DESC,
            observation_id DESC
    """)

    observations = cursor.fetchall()

    print(
        "\nAvailability observations:",
        len(observations)
    )

    if not observations:

        print("No availability observations found.")
        print("Run the availability ETL loader first.")

        return 0

    methods = Counter()
    confidence_levels = Counter()

    estimates = []
    stale_records = 0
    inserted_records = 0
    existing_records = 0

    now = datetime.now(timezone.utc)

    for row in observations:

        (
            observation_id,
            station_id,
            connector_type,
            total,
            available,
            occupied,
            reserved,
            unknown,
            out_of_service,
            collected_at
        ) = row

        (
            estimated,
            lower,
            upper,
            method,
            confidence
        ) = estimate_wait(
            connector_type,
            total,
            available,
            occupied,
            reserved,
            unknown,
            out_of_service
        )

        age_minutes = (
            now - collected_at
        ).total_seconds() / 60

        if (
            age_minutes > MAX_DATA_AGE_MINUTES
            or age_minutes < 0
        ):

            stale_records += 1

            if estimated is not None:
                confidence = "Stale snapshot"

        methods[method] += 1
        confidence_levels[confidence] += 1

        if estimated is not None:
            estimates.append(estimated)

        cursor.execute("""
            SELECT 1
            FROM public.queue_estimates
            WHERE observation_id = %s
              AND estimation_method = %s
            LIMIT 1
        """, (
            observation_id,
            method
        ))

        if cursor.fetchone():

            existing_records += 1
            continue

        cursor.execute("""
            INSERT INTO public.queue_estimates (
                station_id,
                observation_id,
                connector_type,
                available_connectors,
                occupied_connectors,
                estimated_wait_minutes,
                lower_wait_minutes,
                upper_wait_minutes,
                estimation_method,
                confidence_level,
                estimated_at
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s
            )
        """, (
            station_id,
            observation_id,
            connector_type,
            available,
            occupied,
            estimated,
            lower,
            upper,
            method,
            confidence,
            now
        ))

        inserted_records += 1

    print("\n" + "=" * 65)
    print("QUEUE ESTIMATION EXECUTION SUMMARY")
    print("=" * 65)

    print("Records processed:", len(observations))
    print("New estimates inserted:", inserted_records)
    print("Existing estimates skipped:", existing_records)
    print("Stale observations:", stale_records)

    print(
        "Numeric wait estimates:",
        len(estimates)
    )

    print(
        "Unknown or unusable estimates:",
        len(observations) - len(estimates)
    )

    if estimates:

        print(
            "Minimum estimated wait:",
            round(min(estimates), 2),
            "minutes"
        )

        print(
            "Maximum estimated wait:",
            round(max(estimates), 2),
            "minutes"
        )

        print(
            "Average estimated wait:",
            round(
                sum(estimates) / len(estimates),
                2
            ),
            "minutes"
        )

    print("\nESTIMATION METHOD DISTRIBUTION")

    for method, count in methods.items():
        print(f"{method}: {count}")

    print("\nCONFIDENCE LEVEL DISTRIBUTION")

    for confidence, count in confidence_levels.items():
        print(f"{confidence}: {count}")

    cursor.execute("""
        SELECT COUNT(*)
        FROM public.queue_estimates
    """)

    print(
        "\nQueue table count in transaction:",
        cursor.fetchone()[0]
    )

    return len(observations)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--commit",
        action="store_true",
        help="Permanently save queue estimates"
    )

    args = parser.parse_args()

    print("=" * 65)
    print("DYNAMIC QUEUE WAITING TIME ESTIMATION ENGINE")
    print("=" * 65)

    print(
        "Mode:",
        "COMMIT" if args.commit else "DRY RUN"
    )

    run_model_tests()

    connection = get_connection()

    try:

        cursor = connection.cursor()

        load_queue_estimates(cursor)

        if args.commit:

            connection.commit()

            print("\nCOMMIT COMPLETED SUCCESSFULLY")
            print("Queue estimates saved permanently.")

        else:

            connection.rollback()

            print("\nDRY RUN COMPLETED SUCCESSFULLY")
            print("No data rows permanently saved.")

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()

        print("Database connection closed.")


if __name__ == "__main__":
    main()
