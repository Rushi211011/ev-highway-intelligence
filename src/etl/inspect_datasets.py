
import json
import pandas as pd

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

PROCESSED_DIR = BASE_DIR / "data" / "processed"

OUTPUT_DIR = BASE_DIR / "logs"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def inspect_csv(file):

    df = pd.read_csv(file)

    print("\n" + "=" * 70)
    print("DATASET:", file.name)
    print("=" * 70)

    print("Total records:", len(df))
    print("Total columns:", len(df.columns))

    print("\nCOLUMN DETAILS:")

    for column in df.columns:

        print(
            f"{column}: "
            f"{df[column].dtype} | "
            f"Missing: {df[column].isna().sum()}"
        )

    print("\nDuplicate rows:", df.duplicated().sum())

    return {

        "file_name": file.name,

        "total_records": len(df),

        "total_columns": len(df.columns),

        "columns": df.columns.tolist(),

        "data_types": {
            col: str(dtype)
            for col, dtype in df.dtypes.items()
        },

        "missing_values": {
            col: int(count)
            for col, count in df.isna().sum().items()
        },

        "duplicate_rows": int(df.duplicated().sum())
    }


def inspect_json(file):

    with open(file, encoding="utf-8") as f:

        data = json.load(f)

    print("\n" + "=" * 70)
    print("JSON DATASET:", file.name)
    print("=" * 70)

    structure = {}

    if isinstance(data, dict):

        for key, value in data.items():

            structure[key] = type(value).__name__

            if isinstance(value, list):

                print(f"{key}: list ({len(value)} items)")

                if value and isinstance(value[0], dict):

                    print(
                        "Nested columns:",
                        list(value[0].keys())
                    )

                    structure[key] = {
                        "type": "list",
                        "count": len(value),
                        "nested_columns": list(value[0].keys())
                    }

            elif isinstance(value, dict):

                print(f"{key}: {list(value.keys())}")

                structure[key] = {
                    "type": "dict",
                    "keys": list(value.keys())
                }

            else:

                print(f"{key}: {type(value).__name__}")

    elif isinstance(data, list):

        structure["total_items"] = len(data)

        print("Total items:", len(data))

    return {

        "file_name": file.name,

        "structure": structure
    }


def main():

    print("=" * 70)
    print("EV HIGHWAY INTELLIGENCE - DATASET INSPECTION")
    print("=" * 70)

    files = [

        "charging_stations.csv",

        "charger_connectors.csv",

        "charger_availability_latest.csv",

        "traffic_data_latest.csv",

        "route_data_latest.json",

        "route_elevation_latest.csv",

        "route_charging_candidates.csv",

        "station_detours_latest.csv"
    ]

    report = []

    successful = 0
    missing = 0
    failed = 0

    for name in files:

        file = PROCESSED_DIR / name

        if not file.exists():

            print("\n[MISSING]", name)

            missing += 1

            continue

        try:

            if file.suffix == ".csv":

                result = inspect_csv(file)

            else:

                result = inspect_json(file)

            report.append(result)

            successful += 1

        except Exception as error:

            print("[ERROR]", name, str(error))

            failed += 1

    output_file = (
        OUTPUT_DIR / "dataset_inspection_report.json"
    )

    with open(output_file, "w", encoding="utf-8") as f:

        json.dump(report, f, indent=4)

    print("\n" + "=" * 70)
    print("DATASET INSPECTION SUMMARY")
    print("=" * 70)

    print("Expected datasets:", len(files))
    print("Successfully inspected:", successful)
    print("Missing datasets:", missing)
    print("Failed datasets:", failed)

    print("\nReport saved:", output_file)

    if missing == 0 and failed == 0:

        print("\nALL DATASETS INSPECTED SUCCESSFULLY")

    else:

        print("\nDATASET INSPECTION REQUIRES REVIEW")


if __name__ == "__main__":

    main()
