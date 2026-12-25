
import math
import re
import pandas as pd

from rapidfuzz import fuzz
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

MAX_DISTANCE_METERS = 500
HIGH_CONFIDENCE = 85
REVIEW_CONFIDENCE = 65
MIN_SCORE_MARGIN = 10


def normalize_text(value):

    if pd.isna(value):
        return ""

    value = str(value).lower().strip()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def haversine_distance(lat1, lon1, lat2, lon2):

    radius = 6371000

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    delta_lat = lat2 - lat1
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    a = min(1, max(0, a))

    return radius * 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )


def similarity_score(first, second):

    first = normalize_text(first)
    second = normalize_text(second)

    if not first or not second:
        return 0.0

    return fuzz.token_sort_ratio(first, second)


def prepare_dataset(df, id_column):

    required = [
        id_column,
        "station_name",
        "latitude",
        "longitude"
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing dataset columns: {missing}"
        )

    df = df.copy()

    if "address" not in df.columns:
        df["address"] = ""

    df["latitude"] = pd.to_numeric(
        df["latitude"], errors="coerce"
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"], errors="coerce"
    )

    df = df.dropna(
        subset=[id_column, "latitude", "longitude"]
    )

    df = df[
        df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
    ]

    df[id_column] = df[id_column].astype(str)

    return df.drop_duplicates(
        subset=[id_column]
    ).reset_index(drop=True)


def main():

    print("=" * 60)
    print("CROSS-SOURCE CHARGING STATION MATCHING")
    print("=" * 60)

    ocm = pd.read_csv(
        PROCESSED_DIR / "charging_stations.csv"
    )

    tomtom = pd.read_csv(
        PROCESSED_DIR /
        "charger_availability_latest.csv"
    )

    ocm = prepare_dataset(ocm, "station_id")

    tomtom = prepare_dataset(
        tomtom, "availability_id"
    )

    print("Open Charge Map stations:", len(ocm))
    print("TomTom stations:", len(tomtom))

    candidates = []

    for _, ocm_row in ocm.iterrows():

        for _, tt_row in tomtom.iterrows():

            distance = haversine_distance(
                ocm_row["latitude"],
                ocm_row["longitude"],
                tt_row["latitude"],
                tt_row["longitude"]
            )

            if distance > MAX_DISTANCE_METERS:
                continue

            distance_score = max(
                0,
                100 * (
                    1 - distance / MAX_DISTANCE_METERS
                )
            )

            name_score = similarity_score(
                ocm_row["station_name"],
                tt_row["station_name"]
            )

            address_score = similarity_score(
                ocm_row["address"],
                tt_row["address"]
            )

            confidence = (
                0.50 * distance_score
                + 0.35 * name_score
                + 0.15 * address_score
            )

            candidates.append({
                "ocm_station_id":
                    ocm_row["station_id"],

                "ocm_station_name":
                    ocm_row["station_name"],

                "tomtom_availability_id":
                    tt_row["availability_id"],

                "tomtom_station_name":
                    tt_row["station_name"],

                "distance_m":
                    round(distance, 2),

                "distance_score":
                    round(distance_score, 2),

                "name_similarity":
                    round(name_score, 2),

                "address_similarity":
                    round(address_score, 2),

                "matching_confidence":
                    round(confidence, 2)
            })

    if not candidates:

        print("\nNo nearby station pairs found.")
        print("No stations have been merged.")
        return

    matches = pd.DataFrame(candidates)

    matches = matches.sort_values(
        "matching_confidence",
        ascending=False
    ).reset_index(drop=True)

    matches["match_status"] = "Rejected"

    matches.loc[
        matches["matching_confidence"]
        >= REVIEW_CONFIDENCE,
        "match_status"
    ] = "Manual review"

    for index, row in matches.iterrows():

        if row["matching_confidence"] < HIGH_CONFIDENCE:
            continue

        if row["distance_m"] > 100:
            continue

        if row["name_similarity"] < 70:
            continue

        alternatives = matches[
            (
                (
                    matches["ocm_station_id"]
                    == row["ocm_station_id"]
                )
                |
                (
                    matches["tomtom_availability_id"]
                    == row["tomtom_availability_id"]
                )
            )
            & (matches.index != index)
        ]

        if not alternatives.empty:

            next_best = alternatives[
                "matching_confidence"
            ].max()

            margin = (
                row["matching_confidence"] - next_best
            )

            if margin < MIN_SCORE_MARGIN:
                continue

        matches.loc[
            index, "match_status"
        ] = "High-confidence candidate"

    accepted = matches[
        matches["match_status"]
        == "High-confidence candidate"
    ]

    review = matches[
        matches["match_status"] == "Manual review"
    ]

    rejected = matches[
        matches["match_status"] == "Rejected"
    ]

    print("\n" + "=" * 60)
    print("STATION MATCHING SUMMARY")
    print("=" * 60)

    print("OCM stations:", len(ocm))
    print("TomTom stations:", len(tomtom))

    print("Total possible pairs:", len(ocm) * len(tomtom))
    print("Nearby candidate pairs:", len(matches))

    print("High-confidence matches:", len(accepted))
    print("Manual review pairs:", len(review))
    print("Rejected pairs:", len(rejected))

    print(
        "OCM stations without high-confidence match:",
        len(ocm) - accepted["ocm_station_id"].nunique()
    )

    print(
        "TomTom stations without high-confidence match:",
        len(tomtom)
        - accepted["tomtom_availability_id"].nunique()
    )

    print("\nTOP 10 MATCHING RESULTS")

    print(matches[[
        "ocm_station_name",
        "tomtom_station_name",
        "distance_m",
        "matching_confidence",
        "match_status"
    ]].head(10).to_string(index=False))

    print("\nMATCHING COMPLETED SUCCESSFULLY")
    print("No database records modified.")
    print("No matching files saved.")


if __name__ == "__main__":
    main()
