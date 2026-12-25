
import pandas as pd

from database.connection import get_connection

from src.etl.utils import (
    clean_value,
    read_dataset,
    start_pipeline,
    finish_pipeline
)

from src.etl.geometry_utils import create_linestring


PIPELINE_NAME = "load_tomtom_traffic"

REQUIRED_COLUMNS = [
    "location",
    "latitude",
    "longitude",
    "current_speed_kmph",
    "free_flow_speed_kmph",
    "current_travel_time_seconds",
    "free_flow_travel_time_seconds",
    "traffic_delay_seconds",
    "congestion_percent",
    "congestion_level",
    "confidence",
    "road_closure",
    "functional_road_class",
    "segment_coordinates",
    "collected_at_utc",
    "day_of_week",
    "hour_of_day",
    "is_weekend",
    "source"
]


def validate_dataset(df):

    if df[REQUIRED_COLUMNS].isna().any().any():

        raise ValueError(
            "Missing required traffic values"
        )

    if not df["latitude"].between(-90, 90).all():

        raise ValueError("Invalid latitude")

    if not df["longitude"].between(-180, 180).all():

        raise ValueError("Invalid longitude")

    if not df["congestion_percent"].between(
        0, 100
    ).all():

        raise ValueError(
            "Invalid congestion percentage"
        )

    if not df["confidence"].between(0, 1).all():

        raise ValueError("Invalid confidence")

    if not df["hour_of_day"].between(0, 23).all():

        raise ValueError("Invalid hour of day")

    non_negative_columns = [
        "current_speed_kmph",
        "free_flow_speed_kmph",
        "current_travel_time_seconds",
        "free_flow_travel_time_seconds",
        "traffic_delay_seconds"
    ]

    for column in non_negative_columns:

        if (df[column] < 0).any():

            raise ValueError(
                f"Negative values in {column}"
            )

    df["collected_at_utc"] = pd.to_datetime(
        df["collected_at_utc"],
        utc=True,
        errors="raise"
    )

    key_columns = [
        "source",
        "location",
        "latitude",
        "longitude",
        "collected_at_utc"
    ]

    if df.duplicated(key_columns).any():

        raise ValueError(
            "Duplicate traffic observation keys"
        )

    print("[PASS] Traffic dataset validation")

    return df


def load_traffic(cursor, row):

    segment_geometry = create_linestring(
        row["segment_coordinates"]
    )

    cursor.execute("""

        INSERT INTO traffic_observations (

            location_name,
            latitude,
            longitude,
            current_speed_kmph,
            free_flow_speed_kmph,
            current_travel_time_seconds,
            free_flow_travel_time_seconds,
            traffic_delay_seconds,
            congestion_percent,
            congestion_level,
            confidence,
            road_closure,
            functional_road_class,
            day_of_week,
            hour_of_day,
            is_weekend,
            segment_geometry,
            source,
            collected_at

        )

        VALUES (

            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s,
            ST_GeomFromText(%s, 4326),
            %s, %s

        )

        ON CONFLICT (

            source,
            location_name,
            latitude,
            longitude,
            collected_at

        )

        DO UPDATE SET

            current_speed_kmph =
                EXCLUDED.current_speed_kmph,

            free_flow_speed_kmph =
                EXCLUDED.free_flow_speed_kmph,

            current_travel_time_seconds =
                EXCLUDED.current_travel_time_seconds,

            free_flow_travel_time_seconds =
                EXCLUDED.free_flow_travel_time_seconds,

            traffic_delay_seconds =
                EXCLUDED.traffic_delay_seconds,

            congestion_percent =
                EXCLUDED.congestion_percent,

            congestion_level =
                EXCLUDED.congestion_level,

            confidence = EXCLUDED.confidence,

            road_closure = EXCLUDED.road_closure,

            functional_road_class =
                EXCLUDED.functional_road_class,

            day_of_week = EXCLUDED.day_of_week,

            hour_of_day = EXCLUDED.hour_of_day,

            is_weekend = EXCLUDED.is_weekend,

            segment_geometry =
                EXCLUDED.segment_geometry

        RETURNING traffic_id;

    """, (

        clean_value(row["location"]),
        clean_value(row["latitude"]),
        clean_value(row["longitude"]),
        clean_value(row["current_speed_kmph"]),
        clean_value(row["free_flow_speed_kmph"]),
        clean_value(row["current_travel_time_seconds"]),
        clean_value(row["free_flow_travel_time_seconds"]),
        clean_value(row["traffic_delay_seconds"]),
        clean_value(row["congestion_percent"]),
        clean_value(row["congestion_level"]),
        clean_value(row["confidence"]),
        clean_value(row["road_closure"]),
        clean_value(row["functional_road_class"]),
        clean_value(row["day_of_week"]),
        clean_value(row["hour_of_day"]),
        clean_value(row["is_weekend"]),
        segment_geometry,
        clean_value(row["source"]),
        row["collected_at_utc"].to_pydatetime()

    ))

    return cursor.fetchone()[0]


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Traffic ETL Pipeline"
    )

    parser.add_argument(
        "--commit",
        action="store_true",
        help="Permanently save traffic observations"
    )

    args = parser.parse_args()


    connection = None

    print("=" * 60)
    print("TOMTOM TRAFFIC ETL PIPELINE")
    print("=" * 60)

    print("Mode: DRY RUN")

    try:

        connection = get_connection()

        with connection.cursor() as cursor:

            execution_id = start_pipeline(
                cursor,
                PIPELINE_NAME
            )

            df = read_dataset(
                "traffic_data_latest.csv",
                REQUIRED_COLUMNS
            )

            df = validate_dataset(df)

            traffic_ids = []

            print("\nLoading traffic observations...")

            for _, row in df.iterrows():

                traffic_id = load_traffic(
                    cursor,
                    row
                )

                traffic_ids.append(traffic_id)

                print(
                    f"[PASS] {row['location']} | "
                    f"Congestion: "
                    f"{row['congestion_percent']}%"
                )

            cursor.execute("""

                SELECT
                    COUNT(*),

                    COUNT(*) FILTER (
                        WHERE segment_geometry IS NOT NULL
                        AND ST_IsValid(segment_geometry)
                    ),

                    ROUND(
                        AVG(congestion_percent), 2
                    ),

                    ROUND(
                        AVG(current_speed_kmph)::numeric, 2
                    ),

                    MAX(congestion_percent),

                    COUNT(*) FILTER (
                        WHERE road_closure = TRUE
                    )

                FROM traffic_observations

                WHERE traffic_id = ANY(%s);

            """, (traffic_ids,))

            result = cursor.fetchone()

            if result[0] != len(df):

                raise ValueError(
                    "Loaded record count mismatch"
                )

            if result[1] != len(df):

                raise ValueError(
                    "Invalid segment geometries"
                )

            finish_pipeline(
                cursor,
                execution_id,
                "SUCCESS",
                extracted=len(df),
                loaded=len(traffic_ids),
                rejected=0
            )

            print("\n" + "=" * 60)
            print("TRAFFIC ETL EXECUTION SUMMARY")
            print("=" * 60)

            print("Records extracted:", len(df))

            print("Records processed:", result[0])

            print("Valid road geometries:", result[1])

            print("Average congestion (%):", result[2])

            print("Average current speed (km/h):", result[3])

            print("Maximum congestion (%):", result[4])

            print("Road closures detected:", result[5])

            print("Rejected records: 0")

            print("\nCONGESTION LEVEL DISTRIBUTION")

            print(
                df["congestion_level"]
                .value_counts()
                .to_string()
            )

        if args.commit:
            connection.commit()
            print("\nCOMMIT COMPLETED SUCCESSFULLY")
            print("Traffic records permanently saved.")
        else:
            connection.rollback()
            print("\nDRY RUN COMPLETED SUCCESSFULLY")
            print("No data rows permanently saved.")

    except Exception as error:

        if connection is not None:

            connection.rollback()

        print("\nTRAFFIC ETL FAILED")

        print("Error:", error)

        raise SystemExit(1)

    finally:

        if connection is not None:

            connection.close()

            print("Database connection closed.")


if __name__ == "__main__":

    main()
