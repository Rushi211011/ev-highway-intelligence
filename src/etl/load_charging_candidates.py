
import pandas as pd
from src.etl.utils import PROCESSED_DIR


def load_charging_candidates(cursor, route_id, station_map):

    df = pd.read_csv(
        PROCESSED_DIR / "route_charging_candidates.csv"
    )

    required = [
        "availability_id",
        "distance_from_route_km",
        "position_along_route_km"
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    if df[required].isna().any().any():
        raise ValueError("Missing candidate values")

    if df["availability_id"].duplicated().any():
        raise ValueError("Duplicate availability IDs")

    for column in required[1:]:

        df[column] = pd.to_numeric(
            df[column], errors="raise"
        )

        if (df[column] < 0).any():
            raise ValueError(f"Negative values in {column}")

    print("[PASS] Charging candidates validated")

    candidate_ids = []
    unmatched = []

    for _, row in df.iterrows():

        availability_id = str(row["availability_id"])

        station_id = station_map.get(availability_id)

        if station_id is None:
            unmatched.append(availability_id)
            continue

        cursor.execute("""
            INSERT INTO route_charging_candidates (
                route_id,
                station_id,
                distance_from_route_km,
                position_along_route_km
            )
            VALUES (%s, %s, %s, %s)

            ON CONFLICT (route_id, station_id)

            DO UPDATE SET
                distance_from_route_km =
                    EXCLUDED.distance_from_route_km,
                position_along_route_km =
                    EXCLUDED.position_along_route_km

            RETURNING candidate_id;
        """, (
            route_id,
            station_id,
            float(row["distance_from_route_km"]),
            float(row["position_along_route_km"])
        ))

        candidate_ids.append(cursor.fetchone()[0])

    print("\n" + "=" * 60)
    print("CHARGING CANDIDATES ETL SUMMARY")
    print("=" * 60)

    print("Records extracted:", len(df))
    print("Records processed:", len(candidate_ids))
    print("Unmatched stations:", len(unmatched))

    if unmatched:
        raise ValueError(
            f"Unmatched availability IDs: {unmatched}"
        )

    if len(set(candidate_ids)) != len(df):
        raise ValueError("Candidate ID collision")

    print("Minimum route distance (km):",
          df["distance_from_route_km"].min())

    print("Maximum route distance (km):",
          df["distance_from_route_km"].max())

    print("[PASS] Candidate records loaded")

    return len(candidate_ids)
