
import json
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def get_latest_file():

    files = sorted(
        RAW_DIR.glob("charging_stations_*.json")
    )

    if not files:
        raise FileNotFoundError(
            "No charging station dataset found."
        )

    return files[-1]


def clean_text(value):

    if value is None:
        return None

    value = str(value).strip()

    return value if value else None


def clean_number(value):

    try:
        number = float(value)

        if pd.isna(number) or number in (
            float("inf"), float("-inf")
        ):
            return None

        return number

    except (TypeError, ValueError):
        return None


def main():

    input_file = get_latest_file()

    print("=" * 60)
    print("EV CHARGING STATION DATA TRANSFORMATION")
    print("=" * 60)

    print("Input file:", input_file.name)

    with open(input_file, encoding="utf-8") as file:
        raw_data = json.load(file)

    stations = raw_data["stations"]
    collected_at = raw_data.get("collected_at")

    station_records = []
    connector_records = []
    rejected_records = []

    for station in stations:

        station_id = station.get("ID")

        address = station.get("AddressInfo") or {}
        operator = station.get("OperatorInfo") or {}
        status = station.get("StatusType") or {}
        usage = station.get("UsageType") or {}

        connections = station.get("Connections") or []

        latitude = clean_number(
            address.get("Latitude")
        )

        longitude = clean_number(
            address.get("Longitude")
        )

        station_name = clean_text(
            address.get("Title")
        )

        # Data validation
        if station_id is None:
            reason = "Missing station ID"

        elif latitude is None or longitude is None:
            reason = "Missing geographical coordinates"

        elif not (
            -90 <= latitude <= 90
            and -180 <= longitude <= 180
        ):
            reason = "Invalid geographical coordinates"

        elif not station_name:
            reason = "Missing station name"

        else:
            reason = None

        if reason:

            rejected_records.append({
                "station_id": station_id,
                "station_name": station_name,
                "reason": reason
            })

            continue

        power_values = []

        for index, connection in enumerate(connections):

            connection_type = (
                connection.get("ConnectionType") or {}
            )

            current_type = (
                connection.get("CurrentType") or {}
            )

            level = connection.get("Level") or {}

            connector_status = (
                connection.get("StatusType") or {}
            )

            power_kw = clean_number(
                connection.get("PowerKW")
            )

            if power_kw is not None and power_kw <= 0:
                power_kw = None

            if power_kw is not None:
                power_values.append(power_kw)

            connector_id = connection.get("ID")

            if connector_id is None:
                connector_id = f"{station_id}_{index}"

            connector_records.append({

                "connector_id": str(connector_id),
                "station_id": station_id,

                "connector_type": clean_text(
                    connection_type.get("Title")
                ),

                "current_type": clean_text(
                    current_type.get("Title")
                ),

                "charging_level": clean_text(
                    level.get("Title")
                ),

                "power_kw": power_kw,

                "voltage": clean_number(
                    connection.get("Voltage")
                ),

                "amps": clean_number(
                    connection.get("Amps")
                ),

                "quantity": connection.get("Quantity"),

                "operational_status": clean_text(
                    connector_status.get("Title")
                ),

                "collected_at": collected_at
            })

        max_power = (
            max(power_values)
            if power_values else None
        )

        station_records.append({

            "station_id": station_id,
            "station_name": station_name,

            "operator": clean_text(
                operator.get("Title")
            ),

            "latitude": latitude,
            "longitude": longitude,

            "address": clean_text(
                address.get("AddressLine1")
            ),

            "city": clean_text(
                address.get("Town")
            ),

            "state": clean_text(
                address.get("StateOrProvince")
            ),

            "postcode": clean_text(
                address.get("Postcode")
            ),

            "number_of_points": station.get(
                "NumberOfPoints"
            ),

            "operational_status": clean_text(
                status.get("Title")
            ),

            "usage_type": clean_text(
                usage.get("Title")
            ),

            "max_power_kw": max_power,

            "last_verified": station.get(
                "DateLastVerified"
            ),

            "source": "Open Charge Map",
            "collected_at": collected_at
        })

    if not station_records:
        raise SystemExit(
            "ERROR: No valid station records found."
        )

    # Convert records into Pandas DataFrames
    stations_df = pd.DataFrame(station_records)

    connector_columns = [
        "connector_id", "station_id",
        "connector_type", "current_type",
        "charging_level", "power_kw",
        "voltage", "amps", "quantity",
        "operational_status", "collected_at"
    ]

    connectors_df = pd.DataFrame(
        connector_records,
        columns=connector_columns
    )

    rejected_df = pd.DataFrame(
        rejected_records,
        columns=[
            "station_id",
            "station_name",
            "reason"
        ]
    )

    # Remove duplicate records
    station_count_before = len(stations_df)
    connector_count_before = len(connectors_df)

    stations_df = stations_df.drop_duplicates(
        subset=["station_id"]
    )

    connectors_df = connectors_df.drop_duplicates(
        subset=["connector_id"]
    )

    # Charging power classification
    def classify_power(power):

        if pd.isna(power):
            return "Unknown"

        if power < 22:
            return "Below 22 kW"

        elif power < 50:
            return "22-49 kW"

        elif power < 150:
            return "50-149 kW"

        else:
            return "150+ kW"

    stations_df["power_category"] = (
        stations_df["max_power_kw"]
        .apply(classify_power)
    )

    # Save cleaned datasets
    stations_df.to_csv(
        PROCESSED_DIR / "charging_stations.csv",
        index=False
    )

    connectors_df.to_csv(
        PROCESSED_DIR / "charger_connectors.csv",
        index=False
    )

    rejected_df.to_csv(
        PROCESSED_DIR / "rejected_records.csv",
        index=False
    )

    # Generate data quality report
    report = {

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source_file": input_file.name,

        "input_station_records": len(stations),

        "valid_station_records": len(stations_df),

        "connector_records": len(connectors_df),

        "rejected_records": len(rejected_df),

        "duplicate_stations_removed": (
            station_count_before - len(stations_df)
        ),

        "duplicate_connectors_removed": (
            connector_count_before - len(connectors_df)
        ),

        "missing_operator": int(
            stations_df["operator"].isna().sum()
        ),

        "missing_charging_power": int(
            stations_df["max_power_kw"].isna().sum()
        ),

        "missing_number_of_points": int(
            stations_df["number_of_points"].isna().sum()
        ),

        "station_acceptance_rate_percent": round(
            len(stations_df) / len(stations) * 100, 2
        ) if stations else 0,

        "power_category_distribution": {
            str(key): int(value)
            for key, value in
            stations_df["power_category"]
            .value_counts().items()
        }
    }

    with open(
        PROCESSED_DIR / "data_quality_report.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(report, file, indent=4)

    print("\n" + "=" * 60)
    print("DATA TRANSFORMATION SUMMARY")
    print("=" * 60)

    print("Input station records:", len(stations))
    print("Valid charging stations:", len(stations_df))
    print("Connector records:", len(connectors_df))
    print("Rejected records:", len(rejected_df))

    print(
        "Missing charging power:",
        report["missing_charging_power"]
    )

    print(
        "Station acceptance rate:",
        report["station_acceptance_rate_percent"],
        "%"
    )

    print("\nCHARGING POWER DISTRIBUTION")

    print(
        stations_df["power_category"].value_counts()
    )

    print("\nFIRST FIVE CLEANED RECORDS")

    print(
        stations_df[
            [
                "station_id",
                "station_name",
                "max_power_kw",
                "power_category"
            ]
        ].head().to_string(index=False)
    )

    print("\nFiles saved in:", PROCESSED_DIR)

    print("=" * 60)
    print("DATA TRANSFORMATION COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
