
from database.connection import get_connection

from src.etl.utils import (

    clean_value,

    read_dataset,

    start_pipeline,

    finish_pipeline

)

PIPELINE_NAME = "load_ocm_charging_stations"

SOURCE = "Open Charge Map"


def load_station(cursor, row):

    source_station_id = str(
        int(row["station_id"])
    )

    cursor.execute("""

        SELECT station_id

        FROM station_source_mapping

        WHERE source = %s

        AND source_station_id = %s;

    """, (SOURCE, source_station_id))

    existing = cursor.fetchone()

    station_values = (

        clean_value(row["station_name"]),

        clean_value(row["operator"]),

        clean_value(row["address"]),

        clean_value(row["city"]),

        clean_value(row["latitude"]),

        clean_value(row["longitude"]),

        clean_value(row["operational_status"])

    )

    if existing:

        station_id = existing[0]

        cursor.execute("""

            UPDATE charging_stations

            SET

                station_name = %s,

                operator_name = %s,

                address = %s,

                city = %s,

                latitude = %s,

                longitude = %s,

                operational_status = %s,

                updated_at = NOW()

            WHERE station_id = %s;

        """, station_values + (station_id,))

        return station_id, "updated"

    cursor.execute("""

        INSERT INTO charging_stations (

            station_name,

            operator_name,

            address,

            city,

            latitude,

            longitude,

            operational_status

        )

        VALUES (

            %s, %s, %s, %s,

            %s, %s, %s

        )

        RETURNING station_id;

    """, station_values)

    station_id = cursor.fetchone()[0]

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

        );

    """, (

        station_id,

        SOURCE,

        source_station_id

    ))

    return station_id, "inserted"


def load_connector(cursor, row, station_mapping):

    source_station_id = str(
        int(row["station_id"])
    )

    source_connector_id = str(
        int(row["connector_id"])
    )

    station_id = station_mapping.get(
        source_station_id
    )

    if station_id is None:

        raise ValueError(

            f"Station mapping not found: "
            f"{source_station_id}"

        )

    cursor.execute("""

        INSERT INTO charger_connectors (

            station_id,

            connector_type,

            power_kw,

            quantity,

            current_type,

            source,

            source_connector_id

        )

        VALUES (

            %s, %s, %s, %s,

            %s, %s, %s

        )

        ON CONFLICT (

            source,

            source_connector_id

        )

        DO UPDATE SET

            station_id = EXCLUDED.station_id,

            connector_type = EXCLUDED.connector_type,

            power_kw = EXCLUDED.power_kw,

            quantity = EXCLUDED.quantity,

            current_type = EXCLUDED.current_type;

    """, (

        station_id,

        clean_value(row["connector_type"]),

        clean_value(row["power_kw"]),

        clean_value(row["quantity"]),

        clean_value(row["current_type"]),

        SOURCE,

        source_connector_id

    ))


def main():

    print("=" * 60)

    print("OCM CHARGING STATION ETL PIPELINE")

    print("=" * 60)

    connection = None

    execution_id = None

    extracted = 0

    inserted_stations = 0

    updated_stations = 0

    loaded_connectors = 0

    station_mapping = {}

    try:

        connection = get_connection()

        cursor = connection.cursor()

        execution_id = start_pipeline(

            cursor,

            PIPELINE_NAME

        )

        connection.commit()

        stations = read_dataset(

            "charging_stations.csv",

            [

                "station_id",

                "station_name",

                "operator",

                "address",

                "city",

                "latitude",

                "longitude",

                "operational_status"

            ]

        )

        connectors = read_dataset(

            "charger_connectors.csv",

            [

                "connector_id",

                "station_id",

                "connector_type",

                "power_kw",

                "quantity",

                "current_type"

            ]

        )

        extracted = len(stations) + len(connectors)

        # Validate source identifiers

        if stations["station_id"].isna().any():

            raise ValueError(
                "Missing station identifiers"
            )

        if stations["station_id"].duplicated().any():

            raise ValueError(
                "Duplicate station identifiers"
            )

        if connectors["connector_id"].isna().any():

            raise ValueError(
                "Missing connector identifiers"
            )

        if connectors["connector_id"].duplicated().any():

            raise ValueError(
                "Duplicate connector identifiers"
            )

        if connectors["station_id"].isna().any():

            raise ValueError(
                "Missing connector station identifiers"
            )

        # Validate geographical coordinates

        valid_coordinates = (

            stations["latitude"].between(-90, 90)

            &

            stations["longitude"].between(-180, 180)

        )

        if not valid_coordinates.all():

            raise ValueError(
                "Invalid station coordinates"
            )

        # Load charging stations

        print("\nLoading charging stations...")

        for _, row in stations.iterrows():

            station_id, action = load_station(

                cursor,

                row

            )

            source_station_id = str(
                int(row["station_id"])
            )

            station_mapping[source_station_id] = (

                station_id

            )

            if action == "inserted":

                inserted_stations += 1

            else:

                updated_stations += 1

        # Load connectors

        print("\nLoading charger connectors...")

        for _, row in connectors.iterrows():

            load_connector(

                cursor,

                row,

                station_mapping

            )

            loaded_connectors += 1

        total_loaded = (

            inserted_stations

            + updated_stations

            + loaded_connectors

        )

        finish_pipeline(

            cursor,

            execution_id,

            "SUCCESS",

            extracted=extracted,

            loaded=total_loaded,

            rejected=0

        )

        connection.commit()

        print("\n" + "=" * 60)

        print("ETL EXECUTION SUMMARY")

        print("=" * 60)

        print(
            "Records extracted:",
            extracted
        )

        print(
            "New stations inserted:",
            inserted_stations
        )

        print(
            "Existing stations updated:",
            updated_stations
        )

        print(
            "Source mappings resolved:",
            len(station_mapping)
        )

        print(
            "Connectors processed:",
            loaded_connectors
        )

        print(
            "Total records processed:",
            total_loaded
        )

        print("Rejected records: 0")

        print("\nETL PIPELINE COMPLETED SUCCESSFULLY")

    except Exception as error:

        if connection is not None:

            connection.rollback()

            if execution_id is not None:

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
