
import json

from database.connection import get_connection

from src.etl.utils import PROCESSED_DIR

from src.etl.geometry_utils import create_linestring


def load_route(cursor):

    file_path = (
        PROCESSED_DIR / "route_data_latest.json"
    )

    with open(file_path, encoding="utf-8") as f:
        route = json.load(f)

    points = route["route_points"]

    if len(points) != route["total_route_points"]:
        raise ValueError("Route point count mismatch")

    geometry = create_linestring(points)

    print("[PASS] Route coordinates validated")

    cursor.execute("""
        INSERT INTO routes (
            origin,
            destination,
            distance_km,
            travel_time_minutes,
            traffic_delay_minutes,
            no_traffic_time_minutes,
            total_route_points,
            departure_time,
            arrival_time,
            geometry,
            source,
            collected_at
        )
        VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s,
            ST_GeomFromText(%s, 4326),
            %s, %s
        )
        ON CONFLICT (
            source,
            origin,
            destination,
            collected_at
        )
        DO UPDATE SET
            distance_km = EXCLUDED.distance_km,
            travel_time_minutes =
                EXCLUDED.travel_time_minutes,
            traffic_delay_minutes =
                EXCLUDED.traffic_delay_minutes,
            no_traffic_time_minutes =
                EXCLUDED.no_traffic_time_minutes,
            total_route_points =
                EXCLUDED.total_route_points,
            departure_time = EXCLUDED.departure_time,
            arrival_time = EXCLUDED.arrival_time,
            geometry = EXCLUDED.geometry

        RETURNING route_id;

    """, (
        route["origin"],
        route["destination"],
        route["distance_km"],
        route["travel_time_minutes"],
        route["traffic_delay_minutes"],
        route["no_traffic_time_minutes"],
        route["total_route_points"],
        route["departure_time"],
        route["arrival_time"],
        geometry,
        route["source"],
        route["collected_at"]
    ))

    return cursor.fetchone()[0]


def main():

    connection = None

    print("=" * 60)
    print("ROUTE DATA ETL PIPELINE")
    print("=" * 60)
    print("Mode: DRY RUN")

    try:

        connection = get_connection()

        with connection.cursor() as cursor:

            route_id = load_route(cursor)

            cursor.execute("""
                SELECT
                    route_id,
                    origin,
                    destination,
                    distance_km,
                    travel_time_minutes,
                    ST_NPoints(geometry),
                    ST_GeometryType(geometry),
                    ST_SRID(geometry),
                    ST_IsValid(geometry),
                    ROUND(
                        (
                            ST_Length(
                                geometry::geography
                            ) / 1000
                        )::numeric,
                        3
                    )
                FROM routes
                WHERE route_id = %s;
            """, (route_id,))

            result = cursor.fetchone()

            print("\n" + "=" * 60)
            print("ROUTE ETL EXECUTION SUMMARY")
            print("=" * 60)

            labels = [
                "Route ID",
                "Origin",
                "Destination",
                "API distance (km)",
                "Travel time (minutes)",
                "Geometry points",
                "Geometry type",
                "Spatial reference ID",
                "Valid geometry",
                "PostGIS geometry length (km)"
            ]

            for label, value in zip(labels, result):
                print(f"{label}: {value}")

        connection.rollback()

        print("\nDRY RUN COMPLETED SUCCESSFULLY")
        print("No data rows permanently saved.")

    except Exception as error:

        if connection is not None:
            connection.rollback()

        print("\nROUTE ETL FAILED")
        print("Error:", error)

        raise SystemExit(1)

    finally:

        if connection is not None:
            connection.close()

            print("Database connection closed.")


if __name__ == "__main__":
    main()
