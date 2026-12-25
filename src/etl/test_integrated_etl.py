
import pandas as pd
from time import perf_counter

from src.etl.load_traffic import (
    load_traffic,
    validate_dataset as validate_traffic,
    REQUIRED_COLUMNS as TRAFFIC_COLUMNS
)

from src.etl.utils import read_dataset

from src.etl.load_vehicle_profiles import (
    load_vehicle_profiles_to_db
)

from src.etl.load_recommendations import (
    load_recommendations
)

from database.connection import get_connection
from src.etl.utils import PROCESSED_DIR

from src.etl.load_routes import load_route
from src.etl.load_elevation import load_elevation

from src.etl.load_charger_availability import load_station, load_availability
from src.analytics.estimate_queue_waiting import (
    load_queue_estimates, run_model_tests
)

from src.etl.load_charging_candidates import (
    load_charging_candidates
)

from src.etl.load_detours import load_detours


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Integrated EV Highway ETL Pipeline"
    )

    parser.add_argument(
        "--commit",
        action="store_true",
        help="Permanently save records to PostgreSQL"
    )

    args = parser.parse_args()


    connection = None
    started_at = perf_counter()

    if args.commit:
        parser.error(
            "Commit disabled pending data-storage approval."
        )

    print("=" * 60)
    print("INTEGRATED ROUTE ETL PIPELINE")
    print("=" * 60)
    print("Mode:", "COMMIT" if args.commit else "DRY RUN")

    try:

        connection = get_connection()
        connection.autocommit = False

        with connection.cursor() as cursor:

            print("\nLoading parent route...")

            route_id = load_route(cursor)

            print("\nLoading vehicle profiles...")

            vehicle_map = load_vehicle_profiles_to_db(
                cursor
            )

            if not vehicle_map:
                raise RuntimeError(
                    "No vehicle profiles loaded"
                )

            print("\nLoading traffic observations...")

            traffic_df = read_dataset(
                "traffic_data_latest.csv",
                TRAFFIC_COLUMNS
            )

            traffic_df = validate_traffic(traffic_df)

            if traffic_df.empty:
                raise ValueError(
                    "Traffic dataset is empty"
                )

            traffic_ids = []

            for _, row in traffic_df.iterrows():

                traffic_ids.append(
                    load_traffic(cursor, row)
                )

            cursor.execute(
                '''
                SELECT
                    COUNT(*),
                    COUNT(*) FILTER (
                        WHERE segment_geometry IS NOT NULL
                        AND ST_IsValid(segment_geometry)
                    )
                FROM public.traffic_observations
                WHERE traffic_id = ANY(%s);
                ''',
                (traffic_ids,)
            )

            traffic_count, valid_geometries = (
                cursor.fetchone()
            )

            if traffic_count != len(traffic_df):
                raise RuntimeError(
                    "Traffic record count mismatch"
                )

            if valid_geometries != traffic_count:
                raise RuntimeError(
                    "Invalid traffic geometries"
                )

            print(
                "[PASS] Traffic observations:",
                traffic_count
            )

            print("\nLoading parent charging stations...")

            df = pd.read_csv(
    PROCESSED_DIR /
    "charger_availability_latest.csv"
)

            df["collected_at"] = pd.to_datetime(
                df["collected_at"],
                utc=True,
                errors="raise"
            )

            if df["collected_at"].isna().any():
                raise ValueError("Missing collection timestamps")
            

            required = [
                "availability_id",
                "tomtom_station_id"
            ]

            if df[required].isna().any().any():
                raise ValueError("Missing station identifiers")

            stations = df.drop_duplicates(
                subset=["availability_id"]
            )

            station_map = {}

            for _, row in stations.iterrows():

                load_station(cursor, row)

                availability_id = str(
                    row["availability_id"]
                )

                tomtom_id = str(
                    row["tomtom_station_id"]
                )

                cursor.execute("""
                    SELECT DISTINCT station_id
                    FROM station_source_mapping
                    WHERE LOWER(source) LIKE 'tomtom%%'
                    AND source_station_id IN (%s, %s);
                """, (
                    availability_id,
                    tomtom_id
                ))

                matches = cursor.fetchall()

                if len(matches) != 1:
                    raise ValueError(
                        "Missing or ambiguous mapping: "
                        + availability_id
                    )

                station_map[availability_id] = matches[0][0]

            print("Station mappings resolved:",
                  len(station_map))

            print("\nLoading charger availability observations...")

            for _, row in df.iterrows():
                station_id = station_map[str(row["availability_id"])]
                load_availability(cursor, row, station_id)

            cursor.execute("SELECT COUNT(*) FROM public.charger_availability WHERE LOWER(source) = 'tomtom'")
            availability_count = cursor.fetchone()[0]
            if availability_count == 0:
                raise RuntimeError("No TomTom availability observations loaded")
            print("Availability observations in transaction:", availability_count)

            print("\nLoading elevation records...")

            elevation_count = load_elevation(
                cursor, route_id
            )

            print("\nLoading charging candidates...")

            candidate_count = load_charging_candidates(
                cursor,
                route_id,
                station_map
            )

            print("\nLoading station detours...")

            detour_count = load_detours(
                cursor,
                route_id,
                station_map
            )

            print("\nRunning queue estimation...")
            run_model_tests()
            queue_count = load_queue_estimates(cursor)
            if queue_count == 0:
                raise RuntimeError("No availability observations processed by queue engine")
            cursor.execute("SELECT COUNT(*) FROM public.queue_estimates")
            queue_table_count = cursor.fetchone()[0]
            if queue_table_count == 0:
                raise RuntimeError("No queue estimates created")

            print("\nLoading historical recommendations...")

            recommendation_result = (
                load_recommendations(cursor)
            )

            processed = recommendation_result[
                "records_processed"
            ]

            inserted = recommendation_result[
                "records_inserted"
            ]

            skipped = recommendation_result[
                "duplicates_skipped"
            ]

            if processed != inserted + skipped:
                raise RuntimeError(
                    "Recommendation count mismatch"
                )

            print("\nTesting recommendation duplicate prevention...")

            repeated = load_recommendations(cursor)

            if repeated["records_inserted"] != 0:
                raise RuntimeError(
                    "Duplicate recommendation insertion detected"
                )

            if repeated["duplicates_skipped"] != processed:
                raise RuntimeError(
                    "Duplicate prevention count mismatch"
                )

            print("[PASS] Recommendation duplicate prevention")

            print("\n" + "=" * 60)
            print("INTEGRATED ETL EXECUTION SUMMARY")
            print("=" * 60)

            print("Route ID:", route_id)
            print("Station mappings:", len(station_map))
            print("Elevation records:", elevation_count)
            print("Charging candidates:", candidate_count)
            print("Station detours:", detour_count)
            print("Availability observations:", availability_count)
            print("Queue observations processed:", queue_count)
            print("Queue table records:", queue_table_count)
            print("Vehicle profiles:", len(vehicle_map))
            print("Traffic observations:", traffic_count)
            print("Valid traffic geometries:", valid_geometries)
            print("Recommendations processed:", processed)
            print("Recommendations inserted:", inserted)
            print("Existing recommendations skipped:", skipped)
            print("Duplicate test: PASSED")
            print(
                "Processing time:",
                round(perf_counter() - started_at, 3),
                "seconds"
            )

        if args.commit:
            connection.commit()
            print("\nCOMMIT COMPLETED SUCCESSFULLY")
            print("Data permanently saved to PostgreSQL.")
        else:
            connection.rollback()
            print("\nDRY RUN COMPLETED SUCCESSFULLY")
            print("No data rows permanently saved.")

    except Exception as error:

        if connection is not None:
            connection.rollback()

        print("\nINTEGRATED ETL FAILED")
        print("Error:", error)

        raise

    finally:

        if connection is not None:
            connection.close()
            print("Database connection closed.")


if __name__ == "__main__":
    main()
