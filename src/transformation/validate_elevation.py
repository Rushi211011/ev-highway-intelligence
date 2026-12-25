
import numpy as np
import pandas as pd

from database.connection import get_connection


def validate_elevation(df):
    df = df.copy()

    df = df.sort_values(
        "distance_along_route_km"
    ).reset_index(drop=True)

    numeric_columns = [
        "distance_along_route_km",
        "elevation_m"
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column], errors="raise"
        )

    if not np.isfinite(df[numeric_columns]).all().all():
        raise ValueError("Invalid elevation measurements.")

    if df["distance_along_route_km"].duplicated().any():
        raise ValueError("Duplicate route distances.")

    df["segment_distance_m"] = (
        df["distance_along_route_km"].diff() * 1000
    ).fillna(0)

    df["elevation_change_m"] = (
        df["elevation_m"].diff().fillna(0)
    )

    df["gradient_percent"] = (
        df["elevation_change_m"]
        / df["segment_distance_m"].replace(0, np.nan)
        * 100
    ).fillna(0)

    # Flag unusually steep gradients for review.
    df["quality_flag"] = np.where(
        df["gradient_percent"].abs() > 12,
        "REVIEW_REQUIRED",
        "VALID"
    )

    # Experimental smoothing for DEM noise.
    df["smoothed_elevation_m"] = (
        df["elevation_m"]
        .rolling(window=5, center=True, min_periods=1)
        .median()
    )

    df["adjusted_elevation_change_m"] = (
        df["smoothed_elevation_m"].diff().fillna(0)
    )

    df["adjusted_elevation_gain_m"] = (
        df["adjusted_elevation_change_m"].clip(lower=0)
    )

    df["adjusted_elevation_loss_m"] = (
        -df["adjusted_elevation_change_m"].clip(upper=0)
    )

    return df


def main():
    connection = get_connection()

    try:
        query = """
            SELECT
                route_id,
                point_number,
                distance_along_route_km,
                elevation_m
            FROM public.route_elevation
            WHERE route_id = (
                SELECT route_id
                FROM public.route_elevation
                ORDER BY collected_at DESC
                LIMIT 1
            )
            AND collected_at = (
                SELECT MAX(collected_at)
                FROM public.route_elevation
                WHERE route_id = (
                    SELECT route_id
                    FROM public.route_elevation
                    ORDER BY collected_at DESC
                    LIMIT 1
                )
            )
            ORDER BY point_number
        """

        df = pd.read_sql_query(query, connection)

        if df.empty:
            raise ValueError("No elevation records found.")

        result = validate_elevation(df)

        print("\nELEVATION DATA QUALITY REPORT")
        print("=" * 50)
        print("Total points:", len(result))
        print(
            "Flagged gradients:",
            (result["quality_flag"] == "REVIEW_REQUIRED").sum()
        )
        print(
            "Original ascent:",
            round(result["elevation_change_m"].clip(lower=0).sum(), 2),
            "m"
        )
        print(
            "Adjusted ascent:",
            round(result["adjusted_elevation_gain_m"].sum(), 2),
            "m"
        )
        print(
            "Adjusted descent:",
            round(result["adjusted_elevation_loss_m"].sum(), 2),
            "m"
        )

        result.to_csv(
            "data/processed/validated_elevation.csv",
            index=False
        )

        print("\nElevation validation completed.")
        print("Original database records remain unchanged.")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
