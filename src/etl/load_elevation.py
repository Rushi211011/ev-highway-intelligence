
import pandas as pd

from database.connection import get_connection
from src.etl.utils import PROCESSED_DIR
from src.etl.load_routes import load_route


def load_elevation(cursor, route_id):

    df = pd.read_csv(
        PROCESSED_DIR / "route_elevation_latest.csv"
    )

    df = df.rename(columns={
        "point_id": "point_number"
    })

    columns = [
        "point_number",
        "latitude",
        "longitude",
        "distance_along_route_km",
        "elevation_m",
        "segment_distance_m",
        "elevation_change_m",
        "gradient_percent",
        "terrain_type",
        "elevation_gain_m",
        "elevation_loss_m",
        "cumulative_gain_m",
        "cumulative_loss_m",
        "source",
        "collected_at"
    ]

    missing = set(columns) - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    required = [
        "point_number",
        "latitude",
        "longitude",
        "elevation_m",
        "collected_at"
    ]

    if df[required].isna().any().any():
        raise ValueError("Missing required elevation values")

    if not df["latitude"].between(-90, 90).all():
        raise ValueError("Invalid latitude")

    if not df["longitude"].between(-180, 180).all():
        raise ValueError("Invalid longitude")

    df["collected_at"] = pd.to_datetime(
        df["collected_at"],
        utc=True,
        errors="raise"
    )

    if df.duplicated(
        ["point_number", "collected_at"]
    ).any():
        raise ValueError("Duplicate elevation records")

    print("[PASS] Elevation dataset validated")

    elevation_ids = []

    for row in df[columns].itertuples(
        index=False, name=None
    ):

        values = []

        for value in row:

            if pd.isna(value):
                values.append(None)

            elif isinstance(value, pd.Timestamp):
                values.append(value.to_pydatetime())

            else:
                values.append(value)

        cursor.execute("""
            INSERT INTO route_elevation (
                route_id,
                point_number,
                latitude,
                longitude,
                distance_along_route_km,
                elevation_m,
                segment_distance_m,
                elevation_change_m,
                gradient_percent,
                terrain_type,
                elevation_gain_m,
                elevation_loss_m,
                cumulative_gain_m,
                cumulative_loss_m,
                source,
                collected_at
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s
            )
            ON CONFLICT (
                route_id,
                point_number,
                collected_at
            )
            DO UPDATE SET
                latitude = EXCLUDED.latitude,
                longitude = EXCLUDED.longitude,
                distance_along_route_km =
                    EXCLUDED.distance_along_route_km,
                elevation_m = EXCLUDED.elevation_m,
                segment_distance_m =
                    EXCLUDED.segment_distance_m,
                elevation_change_m =
                    EXCLUDED.elevation_change_m,
                gradient_percent =
                    EXCLUDED.gradient_percent,
                terrain_type = EXCLUDED.terrain_type,
                elevation_gain_m =
                    EXCLUDED.elevation_gain_m,
                elevation_loss_m =
                    EXCLUDED.elevation_loss_m,
                cumulative_gain_m =
                    EXCLUDED.cumulative_gain_m,
                cumulative_loss_m =
                    EXCLUDED.cumulative_loss_m,
                source = EXCLUDED.source

            RETURNING elevation_id;

        """, (route_id, *values))

        elevation_ids.append(cursor.fetchone()[0])

    cursor.execute("""
        SELECT
            COUNT(*),
            MIN(elevation_m),
            MAX(elevation_m),
            ROUND(AVG(elevation_m), 2),
            SUM(elevation_gain_m),
            SUM(elevation_loss_m),
            MAX(gradient_percent),
            MIN(gradient_percent),
            COUNT(*) FILTER (
                WHERE ST_IsValid(geometry)
            )
        FROM route_elevation
        WHERE elevation_id = ANY(%s);
    """, (elevation_ids,))

    result = cursor.fetchone()

    if result[0] != len(df) or result[8] != len(df):
        raise ValueError("Elevation record validation failed")

    print("\n" + "=" * 60)
    print("ELEVATION ETL EXECUTION SUMMARY")
    print("=" * 60)

    print("Route ID:", route_id)
    print("Records extracted:", len(df))
    print("Records processed:", result[0])
    print("Minimum elevation (m):", result[1])
    print("Maximum elevation (m):", result[2])
    print("Average elevation (m):", result[3])
    print("Total elevation gain (m):", result[4])
    print("Total elevation loss (m):", result[5])
    print("Maximum gradient (%):", result[6])
    print("Minimum gradient (%):", result[7])
    print("Valid spatial geometries:", result[8])

    print("\nTERRAIN TYPE DISTRIBUTION")
    print(df["terrain_type"].value_counts().to_string())

    return len(elevation_ids)


def main():

    connection = None

    print("=" * 60)
    print("ROUTE ELEVATION ETL PIPELINE")
    print("=" * 60)
    print("Mode: DRY RUN")

    try:

        connection = get_connection()
        connection.autocommit = False

        with connection.cursor() as cursor:

            print("\nLoading parent route...")

            route_id = load_route(cursor)

            print("Loading elevation points...")

            load_elevation(cursor, route_id)

        connection.rollback()

        print("\nDRY RUN COMPLETED SUCCESSFULLY")
        print("No data rows permanently saved.")

    except Exception as error:

        if connection is not None:
            connection.rollback()

        print("\nELEVATION ETL FAILED")
        print("Error:", error)

        raise SystemExit(1)

    finally:

        if connection is not None:
            connection.close()
            print("Database connection closed.")


if __name__ == "__main__":
    main()
