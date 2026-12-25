
import os
import json
import time
import requests
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

API_URL = (
    "https://api.tomtom.com/traffic/services/4/"
    "flowSegmentData/absolute/10/json"
)

LOCATIONS = [
    ("Wakad", 18.5987, 73.7639),
    ("Ravet", 18.6510, 73.7390),
    ("Somatane", 18.6970, 73.7040),
    ("Talegaon", 18.7350, 73.6750),
    ("Kamshet", 18.7600, 73.5500),
    ("Lonavala", 18.7546, 73.4062),
    ("Khandala", 18.7580, 73.3760),
    ("Khopoli", 18.7850, 73.3450),
    ("Khalapur", 18.8330, 73.2830),
    ("Chowk", 18.9060, 73.2290),
    ("Panvel", 18.9894, 73.1175),
    ("Kalamboli", 19.0330, 73.1020)
]


def fetch_traffic(latitude, longitude):

    params = {
        "key": API_KEY,
        "point": f"{latitude},{longitude}",
        "unit": "KMPH"
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    return response.json()


def calculate_congestion(current_speed, free_flow_speed):

    if current_speed is None:
        return None

    if free_flow_speed is None or free_flow_speed <= 0:
        return None

    return round(
        max(0, 1 - current_speed / free_flow_speed) * 100,
        2
    )


def classify_congestion(congestion, road_closure):

    if road_closure is True:
        return "Road closed"

    if congestion is None:
        return "Unknown"

    if congestion >= 75:
        return "Severe"

    if congestion >= 50:
        return "Heavy"

    if congestion >= 25:
        return "Moderate"

    return "Low"


def main():

    if not API_KEY:
        raise SystemExit("ERROR: TomTom API key missing.")

    raw_records = []
    processed_records = []
    failed_locations = []

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    print("=" * 60)
    print("PUNE-MUMBAI LIVE TRAFFIC DATA COLLECTION")
    print("=" * 60)

    for name, latitude, longitude in LOCATIONS:

        print(f"\nCollecting traffic near {name}...")

        try:

            data = fetch_traffic(latitude, longitude)

            collected_at = datetime.now(timezone.utc)

            local_time = collected_at.astimezone(
                ZoneInfo("Asia/Kolkata")
            )

            raw_records.append({
                "location": name,
                "query_latitude": latitude,
                "query_longitude": longitude,
                "collected_at": collected_at.isoformat(),
                "response": data
            })

            traffic = data["flowSegmentData"]

            current_speed = traffic.get("currentSpeed")
            free_flow_speed = traffic.get("freeFlowSpeed")

            current_time = traffic.get("currentTravelTime")
            free_flow_time = traffic.get("freeFlowTravelTime")

            road_closure = traffic.get("roadClosure")

            if current_time is not None and free_flow_time is not None:
                delay = max(0, current_time - free_flow_time)
            else:
                delay = None

            congestion = calculate_congestion(
                current_speed,
                free_flow_speed
            )

            congestion_level = classify_congestion(
                congestion,
                road_closure
            )

            coordinates = (
                traffic.get("coordinates") or {}
            ).get("coordinate", [])

            processed_records.append({

                "location": name,
                "latitude": latitude,
                "longitude": longitude,

                "current_speed_kmph": current_speed,
                "free_flow_speed_kmph": free_flow_speed,

                "current_travel_time_seconds": current_time,
                "free_flow_travel_time_seconds": free_flow_time,

                "traffic_delay_seconds": delay,

                "congestion_percent": congestion,
                "congestion_level": congestion_level,

                "confidence": traffic.get("confidence"),
                "road_closure": road_closure,

                "functional_road_class": traffic.get("frc"),

                "segment_coordinates": json.dumps(coordinates),

                "collected_at_utc": collected_at.isoformat(),
                "collected_at_ist": local_time.isoformat(),

                "day_of_week": local_time.strftime("%A"),
                "hour_of_day": local_time.hour,

                "is_weekend": local_time.weekday() >= 5,

                "source": "TomTom"
            })

            print("Current speed:", current_speed, "km/h")
            print("Free-flow speed:", free_flow_speed, "km/h")
            print("Traffic delay:", delay, "seconds")
            print("Congestion:", congestion, "%")
            print("Congestion level:", congestion_level)

        except requests.HTTPError as error:

            status = error.response.status_code

            print("HTTP error:", status)
            failed_locations.append(name)

            if status == 429:
                print("API rate limit reached.")
                break

        except (
            requests.RequestException,
            KeyError,
            ValueError
        ) as error:

            print("Request failed:", type(error).__name__)
            failed_locations.append(name)

        time.sleep(1)

    raw_file = RAW_DIR / f"traffic_data_{timestamp}.json"

    with open(raw_file, "w", encoding="utf-8") as file:

        json.dump(
            {
                "source": "TomTom",
                "failed_locations": failed_locations,
                "observations": raw_records
            },
            file,
            indent=4
        )

    if not processed_records:
        raise SystemExit(
            "No valid traffic records. Raw results saved."
        )

    df = pd.DataFrame(processed_records)

    csv_file = (
        PROCESSED_DIR / f"traffic_data_{timestamp}.csv"
    )

    df.to_csv(csv_file, index=False)

    df.to_csv(
        PROCESSED_DIR / "traffic_data_latest.csv",
        index=False
    )

    print("\n" + "=" * 60)
    print("TRAFFIC DATA COLLECTION SUMMARY")
    print("=" * 60)

    print("Planned locations:", len(LOCATIONS))
    print("Successful observations:", len(df))
    print("Failed locations:", len(failed_locations))

    print(
        "Unattempted locations:",
        len(LOCATIONS) - len(df) - len(failed_locations)
    )

    print(
        "Average sampled congestion:",
        round(df["congestion_percent"].mean(), 2),
        "%"
    )

    print("\nCONGESTION DISTRIBUTION")

    print(df["congestion_level"].value_counts())

    print("\nTOP 5 CONGESTED LOCATIONS")

    print(
        df.sort_values(
            "congestion_percent",
            ascending=False
        )[
            [
                "location",
                "current_speed_kmph",
                "congestion_percent",
                "congestion_level"
            ]
        ].head(5).to_string(index=False)
    )

    print("\nRaw file:", raw_file)
    print("Processed file:", csv_file)

    print("=" * 60)
    print("TRAFFIC DATA COLLECTION COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    main()
