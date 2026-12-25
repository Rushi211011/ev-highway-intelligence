import argparse
import math

from database.connection import get_connection

from src.analytics.energy_consumption import (
    load_vehicle_profiles
)


def validate_profile(key, profile):

    positive_fields = [
        "battery_capacity_kwh",
        "vehicle_mass_kg",
        "base_consumption_kwh_per_km",
        "max_charging_power_kw"
    ]

    for field in positive_fields:

        value = profile[field]

        if (
            not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(
                f"{key}: Invalid {field}"
            )

    drivetrain = profile["drivetrain_efficiency"]
    regenerative = profile["regenerative_efficiency"]

    if not 0 < drivetrain <= 1:
        raise ValueError(
            f"{key}: Invalid drivetrain efficiency"
        )

    if not 0 <= regenerative <= 1:
        raise ValueError(
            f"{key}: Invalid regenerative efficiency"
        )

    connectors = profile.get(
        "compatible_connectors", []
    )

    if len(connectors) != 1:
        raise ValueError(
            f"{key}: Expected exactly one connector type"
        )

    return True


def load_vehicle_profiles_to_db(cursor):

    profiles = load_vehicle_profiles()

    vehicle_mapping = {}

    for key, profile in profiles.items():

        validate_profile(key, profile)

        cursor.execute(
            """
            INSERT INTO vehicle_profiles (
                manufacturer,
                model_name,
                variant,
                usable_battery_capacity_kwh,
                vehicle_mass_kg,
                base_consumption_kwh_per_km,
                max_dc_charging_kw,
                connector_type,
                drivetrain_efficiency,
                regenerative_efficiency,
                specification_source
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            ON CONFLICT (
                manufacturer,
                model_name,
                variant
            )
            DO UPDATE SET
                usable_battery_capacity_kwh =
                    EXCLUDED.usable_battery_capacity_kwh,
                vehicle_mass_kg =
                    EXCLUDED.vehicle_mass_kg,
                base_consumption_kwh_per_km =
                    EXCLUDED.base_consumption_kwh_per_km,
                max_dc_charging_kw =
                    EXCLUDED.max_dc_charging_kw,
                connector_type =
                    EXCLUDED.connector_type,
                drivetrain_efficiency =
                    EXCLUDED.drivetrain_efficiency,
                regenerative_efficiency =
                    EXCLUDED.regenerative_efficiency,
                specification_source =
                    EXCLUDED.specification_source

            RETURNING vehicle_id;
            """,
            (
                "Generic",
                profile["vehicle_name"],
                key,
                profile["battery_capacity_kwh"],
                profile["vehicle_mass_kg"],
                profile["base_consumption_kwh_per_km"],
                profile["max_charging_power_kw"],
                profile["compatible_connectors"][0],
                profile["drivetrain_efficiency"],
                profile["regenerative_efficiency"],
                "Internal generic EV model; "
                "not manufacturer-certified"
            )
        )

        vehicle_id = cursor.fetchone()[0]

        vehicle_mapping[key] = vehicle_id

        print(
            f"[PASS] {profile['vehicle_name']} | "
            f"Vehicle ID: {vehicle_id}"
        )

    return vehicle_mapping


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--commit",
        action="store_true",
        help="Permanently save vehicle profiles"
    )

    args = parser.parse_args()

    connection = get_connection()

    try:

        connection.autocommit = False

        with connection.cursor() as cursor:

            print("\nVEHICLE PROFILE ETL")
            print("=" * 60)

            mapping = load_vehicle_profiles_to_db(
                cursor
            )

            cursor.execute(
                """
                SELECT
                    vehicle_id,
                    model_name,
                    variant,
                    usable_battery_capacity_kwh,
                    max_dc_charging_kw
                FROM vehicle_profiles
                ORDER BY vehicle_id;
                """
            )

            print("\nDatabase vehicle profiles:")

            for row in cursor.fetchall():
                print(row)

            print("\n" + "=" * 60)
            print("ETL EXECUTION SUMMARY")
            print("=" * 60)

            print(
                "Profiles processed:",
                len(mapping)
            )

            print(
                "Vehicle mapping:",
                mapping
            )

            if args.commit:

                connection.commit()

                print("\nCOMMIT COMPLETED SUCCESSFULLY")

            else:

                connection.rollback()

                print("\nDRY RUN COMPLETED SUCCESSFULLY")
                print("No records permanently saved.")

    except Exception as error:

        connection.rollback()

        print("\nETL FAILED:", error)

        raise

    finally:

        connection.close()

        print("Database connection closed.")


if __name__ == "__main__":
    main()