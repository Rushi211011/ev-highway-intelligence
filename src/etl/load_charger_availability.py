
import argparse
import pandas as pd

from database.connection import get_connection

from src.etl.utils import (
    clean_value,
    read_dataset,
    start_pipeline,
    finish_pipeline
)

PIPELINE_NAME = "load_tomtom_charger_availability"

SOURCE = "TomTom"

AVAILABILITY_SOURCE = "TomTom Availability"

REQUIRED_COLUMNS = [
    "availability_id",
    "tomtom_station_id",
    "station_name",
    "latitude",
    "longitude",
    "address",
    "search_location",
    "connector_type",
    "total_connectors",
    "available",
    "occupied",
    "reserved",
    "unknown",
    "out_of_service",
    "occupancy_percent",
    "charger_status",
    "source",
    "collected_at"
]


def find_station(cursor, source, source_id):

    cursor.execute("""
        SELECT station_id
        FROM station_source_mapping
        WHERE source = %s
        AND source_station_id = %s;
    """, (source, source_id))

    result = cursor.fetchone()

    return result[0] if result else None


def save_mapping(cursor, station_id, source, source_id):

    cursor.execute("""
        INSERT INTO station_source_mapping (
            station_id,
            source,
            source_station_id,
            matching_method,
            matching_confidence
        )
        VALUES (
            %s, %s, %s,
            'Original source identifier',
            1.0
        )
        ON CONFLICT (source, source_station_id)
        DO NOTHING;
    """, (station_id, source, source_id))

    mapped_station = find_station(
        cursor, source, source_id
    )

    if mapped_station != station_id:

        raise ValueError(
            f"Conflicting station mapping: {source_id}"
        )


def load_station(cursor, row):

    tomtom_id = str(row["tomtom_station_id"])

    availability_id = str(row["availability_id"])

    station_id = find_station(
        cursor,
        SOURCE,
        tomtom_id
    )

    availability_station = find_station(
        cursor,
        AVAILABILITY_SOURCE,
        availability_id
    )

    if (
        station_id is not None
        and availability_station is not None
        and station_id != availability_station
    ):

        raise ValueError(
            "Conflicting TomTom station identifiers"
        )

    station_id = station_id or availability_station

    values = (
        clean_value(row["station_name"]),
        clean_value(row["address"]),
        clean_value(row["latitude"]),
        clean_value(row["longitude"])
    )

    if station_id is not None:

        cursor.execute("""
            UPDATE charging_stations
            SET
                station_name = %s,
                address = %s,
                latitude = %s,
                longitude = %s,
                updated_at = NOW()
            WHERE station_id = %s;
        """, values + (station_id,))

        action = "updated"

    else:

        cursor.execute("""
            INSERT INTO charging_stations (
                station_name,
                address,
                latitude,
                longitude
            )
            VALUES (%s, %s, %s, %s)
            RETURNING station_id;
        """, values)

        station_id = cursor.fetchone()[0]

        action = "inserted"

    save_mapping(
        cursor,
        station_id,
        SOURCE,
        tomtom_id
    )

    save_mapping(
        cursor,
        station_id,
        AVAILABILITY_SOURCE,
        availability_id
    )

    return station_id, action


def load_availability(cursor, row, station_id):

    cursor.execute("""
        INSERT INTO charger_availability (
            station_id,
            availability_id,
            connector_type,
            total_connectors,
            available,
            occupied,
            reserved,
            unknown,
            out_of_service,
            occupancy_percent,
            charger_status,
            source,
            collected_at
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s
        )
        ON CONFLICT (
            source,
            availability_id,
            connector_type,
            collected_at
        )
        DO UPDATE SET
            station_id = EXCLUDED.station_id,
            total_connectors = EXCLUDED.total_connectors,
            available = EXCLUDED.available,
            occupied = EXCLUDED.occupied,
            reserved = EXCLUDED.reserved,
            unknown = EXCLUDED.unknown,
            out_of_service = EXCLUDED.out_of_service,
            occupancy_percent = EXCLUDED.occupancy_percent,
            charger_status = EXCLUDED.charger_status;
    """, (
        station_id,
        str(row["availability_id"]),
        clean_value(row["connector_type"]),
        clean_value(row["total_connectors"]),
        clean_value(row["available"]),
        clean_value(row["occupied"]),
        clean_value(row["reserved"]),
        clean_value(row["unknown"]),
        clean_value(row["out_of_service"]),
        clean_value(row["occupancy_percent"]),
        clean_value(row["charger_status"]),
        SOURCE,
        row["collected_at"].to_pydatetime()
    ))


def validate_dataset(df):

    required_non_null = [
        col for col in REQUIRED_COLUMNS
        if col != "occupancy_percent"
    ]

    if df[required_non_null].isna().any().any():

        raise ValueError(
            "Missing required availability values"
        )

    valid_coordinates = (
        df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
    )

    if not valid_coordinates.all():

        raise ValueError("Invalid coordinates")

    count_columns = [
        "total_connectors",
        "available",
        "occupied",
        "reserved",
        "unknown",
        "out_of_service"
    ]

    for column in count_columns:

        df[column] = pd.to_numeric(
            df[column], errors="raise"
        )

        if (
            (df[column] < 0)
            | (df[column] % 1 != 0)
        ).any():

            raise ValueError(
                f"Invalid connector count: {column}"
            )

        df[column] = df[column].astype(int)

    status_total = df[
        count_columns[1:]
    ].sum(axis=1)

    if (status_total != df["total_connectors"]).any():

        raise ValueError(
            "Connector status totals do not match"
        )

    df["occupancy_percent"] = pd.to_numeric(
        df["occupancy_percent"],
        errors="raise"
    )

    occupancy = df["occupancy_percent"].dropna()

    if not occupancy.between(0, 100).all():

        raise ValueError(
            "Invalid occupancy percentage"
        )

    df["collected_at"] = pd.to_datetime(
        df["collected_at"],
        utc=True,
        errors="raise"
    )

    key_columns = [
        "availability_id",
        "connector_type",
        "collected_at"
    ]

    if df.duplicated(key_columns).any():

        raise ValueError(
            "Duplicate availability observation keys"
        )

    print("[PASS] Dataset validation successful")

    return df


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--commit",
        action="store_true",
        help="Persist data only if API licence permits"
    )

    args = parser.parse_args()

    connection = None

    execution_id = None

    extracted = 0

    inserted_stations = 0

    updated_stations = 0

    loaded_observations = 0

    station_mapping = {}

    print("=" * 60)
    print("TOMTOM CHARGER AVAILABILITY ETL")
    print("=" * 60)

    print(
        "Mode:",
        "PERSISTENT" if args.commit else "DRY RUN"
    )

    try:

        connection = get_connection()

        cursor = connection.cursor()

        execution_id = start_pipeline(
            cursor,
            PIPELINE_NAME
        )

        if args.commit:

            connection.commit()

        df = read_dataset(
            "charger_availability_latest.csv",
            REQUIRED_COLUMNS
        )

        extracted = len(df)

        df = validate_dataset(df)

        print("\nLoading TomTom stations...")

        unique_stations = df.drop_duplicates(
            subset=[
                "tomtom_station_id",
                "availability_id"
            ]
        )

        for _, row in unique_stations.iterrows():

            station_id, action = load_station(
                cursor, row
            )

            key = (
                str(row["tomtom_station_id"]),
                str(row["availability_id"])
            )

            station_mapping[key] = station_id

            if action == "inserted":

                inserted_stations += 1

            else:

                updated_stations += 1

        print("\nLoading availability observations...")

        for _, row in df.iterrows():

            key = (
                str(row["tomtom_station_id"]),
                str(row["availability_id"])
            )

            station_id = station_mapping[key]

            load_availability(
                cursor,
                row,
                station_id
            )

            loaded_observations += 1

        finish_pipeline(
            cursor,
            execution_id,
            "SUCCESS",
            extracted=extracted,
            loaded=loaded_observations,
            rejected=0
        )

        cursor.execute("""
            SELECT COUNT(*)
            FROM charger_availability
            WHERE source = %s;
        """, (SOURCE,))

        database_count = cursor.fetchone()[0]

        print("\n" + "=" * 60)
        print("ETL EXECUTION SUMMARY")
        print("=" * 60)

        print("Records extracted:", extracted)

        print(
            "Unique TomTom station IDs:",
            df["tomtom_station_id"].nunique()
        )

        print(
            "Unique availability IDs:",
            df["availability_id"].nunique()
        )

        print(
            "New stations inserted:",
            inserted_stations
        )

        print(
            "Existing station updates:",
            updated_stations
        )

        print(
            "Availability records processed:",
            loaded_observations
        )

        print(
            "Unknown occupancy records:",
            df["occupancy_percent"].isna().sum()
        )

        print(
            "Availability table count in transaction:",
            database_count
        )

        print("\nCHARGER STATUS DISTRIBUTION")

        print(
            df["charger_status"]
            .value_counts()
            .to_string()
        )

        if args.commit:

            connection.commit()

            print("\nETL PIPELINE COMPLETED SUCCESSFULLY")

        else:

            connection.rollback()

            print("\nDRY RUN COMPLETED SUCCESSFULLY")

            print("No data rows permanently saved.")

    except Exception as error:

        if connection is not None:

            connection.rollback()

            if execution_id is not None and args.commit:

                with connection.cursor() as cursor:

                    finish_pipeline(
                        cursor,
                        execution_id,
                        "FAILED",
                        extracted=extracted,
                        loaded=0,
                        error_message=str(error)
                    )

                connection.commit()

        print("\nETL PIPELINE FAILED")

        print("Error:", error)

        raise SystemExit(1)

    finally:

        if connection is not None:

            connection.close()

            print("Database connection closed.")


if __name__ == "__main__":

    main()
