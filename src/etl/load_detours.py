
import pandas as pd
import math

from src.etl.utils import PROCESSED_DIR


def load_detours(cursor, route_id, station_map):

    df = pd.read_csv(
        PROCESSED_DIR / "station_detours_latest.csv"
    )

    numeric_columns = [
        "baseline_distance_km",
        "baseline_travel_time_minutes",
        "distance_to_station_km",
        "time_to_station_minutes",
        "remaining_distance_km",
        "total_route_distance_km",
        "total_route_time_minutes",
        "additional_distance_km",
        "additional_time_minutes",
        "estimated_additional_energy_kwh",
        "estimated_energy_to_station_kwh",
        "energy_assumption_kwh_per_km",
        "traffic_delay_minutes"
    ]

    columns = numeric_columns + [
        "departure_time",
        "collected_at",
        "source"
    ]

    required = ["availability_id"] + columns

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    for column in numeric_columns:

        df[column] = pd.to_numeric(
            df[column], errors="raise"
        )

        if not df[column].dropna().map(math.isfinite).all():
            raise ValueError(f"Invalid values in {column}")

    for column in ["departure_time", "collected_at"]:

        df[column] = pd.to_datetime(
            df[column],
            utc=True,
            errors="raise"
        )

    if df[
        ["availability_id", "collected_at", "source"]
    ].isna().any().any():
        raise ValueError("Missing required detour values")

    if df.duplicated(
        ["availability_id", "collected_at"]
    ).any():
        raise ValueError("Duplicate detour records")

    print("[PASS] Detour dataset validated")

    detour_ids = []
    unmatched = []

    insert_columns = ", ".join(
        ["route_id", "station_id"] + columns
    )

    placeholders = ", ".join(
        ["%s"] * (len(columns) + 2)
    )

    update_columns = ", ".join(
        f"{column} = EXCLUDED.{column}"
        for column in columns
        if column != "collected_at"
    )

    query = f"""
        INSERT INTO station_detours (
            {insert_columns}
        )
        VALUES ({placeholders})

        ON CONFLICT (
            route_id,
            station_id,
            collected_at
        )

        DO UPDATE SET {update_columns}

        RETURNING detour_id;
    """

    for _, row in df.iterrows():

        availability_id = str(row["availability_id"])

        station_id = station_map.get(availability_id)

        if station_id is None:
            unmatched.append(availability_id)
            continue

        values = []

        for column in columns:

            value = row[column]

            if pd.isna(value):
                values.append(None)

            elif isinstance(value, pd.Timestamp):
                values.append(value.to_pydatetime())

            elif column in numeric_columns:
                values.append(float(value))

            else:
                values.append(str(value))

        cursor.execute(
            query,
            (route_id, station_id, *values)
        )

        detour_ids.append(cursor.fetchone()[0])

    print("\n" + "=" * 60)
    print("STATION DETOUR ETL SUMMARY")
    print("=" * 60)

    print("Records extracted:", len(df))
    print("Records processed:", len(detour_ids))
    print("Unmatched stations:", len(unmatched))

    if unmatched:
        raise ValueError(
            f"Unmatched availability IDs: {unmatched}"
        )

    if len(set(detour_ids)) != len(df):
        raise ValueError("Detour ID collision")

    print("Average additional distance (km):",
          round(df["additional_distance_km"].mean(), 2))

    print("Average additional time (minutes):",
          round(df["additional_time_minutes"].mean(), 2))

    print("Average additional energy (kWh):",
          round(df["estimated_additional_energy_kwh"].mean(), 2))

    print("[PASS] Detour records loaded")

    return len(detour_ids)
