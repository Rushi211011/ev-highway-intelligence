
import pandas as pd

from sqlalchemy import text
from database.connection import (
    get_connection,
    get_engine
)


def main():

    connection = None
    engine = None

    print("=" * 60)
    print("EV HIGHWAY DATABASE CONNECTION TEST")
    print("=" * 60)

    try:

        # Test 1: PostgreSQL connection

        connection = get_connection()

        print("\n[PASS] PostgreSQL connection successful")

        with connection.cursor() as cursor:

            cursor.execute(
                "SELECT current_database();"
            )

            print(
                "Database:",
                cursor.fetchone()[0]
            )

            cursor.execute(
                "SELECT current_user;"
            )

            print(
                "Database user:",
                cursor.fetchone()[0]
            )

            cursor.execute(
                "SELECT version();"
            )

            print(
                "\nPostgreSQL version:",
                cursor.fetchone()[0]
            )

            # Test 2: PostGIS extension

            cursor.execute(
                "SELECT PostGIS_Version();"
            )

            print(
                "\nPostGIS version:",
                cursor.fetchone()[0]
            )

            print("[PASS] PostGIS extension working")

            # Test 3: Geospatial point

            cursor.execute("""
                SELECT ST_AsText(
                    ST_SetSRID(
                        ST_MakePoint(
                            73.8567,
                            18.5204
                        ),
                        4326
                    )
                );
            """)

            print(
                "\nPune coordinates:",
                cursor.fetchone()[0]
            )

            print("[PASS] Geospatial point test")

            # Test 4: Spatial distance calculation

            cursor.execute("""
                SELECT ROUND(
                    (
                        ST_Distance(
                            ST_SetSRID(
                                ST_MakePoint(
                                    73.8567,
                                    18.5204
                                ),
                                4326
                            )::geography,

                            ST_SetSRID(
                                ST_MakePoint(
                                    72.8777,
                                    19.0760
                                ),
                                4326
                            )::geography
                        ) / 1000
                    )::numeric,
                    2
                );
            """)

            print(
                "\nPune-Mumbai geographical distance:",
                cursor.fetchone()[0],
                "km"
            )

            print("[PASS] Spatial distance calculation")

        # Test 5: SQLAlchemy connection

        engine = get_engine()

        with engine.connect() as conn:

            result = conn.execute(
                text("SELECT 1")
            ).scalar()

            assert result == 1

        print("\n[PASS] SQLAlchemy connection")

        # Test 6: Pandas integration

        df = pd.read_sql(

            """
            SELECT
                current_database() AS database_name,
                current_user AS database_user,
                NOW() AS server_time;
            """,

            engine
        )

        print("\nPANDAS DATABASE TEST")

        print(df.to_string(index=False))

        print("\n[PASS] Pandas integration")

        print("\n" + "=" * 60)
        print("ALL 6 DATABASE TESTS PASSED")
        print("=" * 60)

    except Exception as error:

        print("\n[FAIL] Database test failed")

        print("Error:", error)

        raise SystemExit(1)

    finally:

        if connection is not None:

            connection.close()

        if engine is not None:

            engine.dispose()

        print("\nDatabase connections closed.")


if __name__ == "__main__":

    main()
