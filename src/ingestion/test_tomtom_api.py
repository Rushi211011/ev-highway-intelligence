
import os
import requests

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

if not API_KEY:
    raise SystemExit("ERROR: TomTom API key missing.")

# Initial test location near Lonavala
LATITUDE = 18.7546
LONGITUDE = 73.4062

API_URL = (
    "https://api.tomtom.com/traffic/services/4/"
    "flowSegmentData/absolute/10/json"
)

params = {
    "key": API_KEY,
    "point": f"{LATITUDE},{LONGITUDE}",
    "unit": "KMPH"
}

try:

    response = requests.get(
        API_URL,
        params=params,
        timeout=30
    )

    print("HTTP Status Code:", response.status_code)

    response.raise_for_status()

    data = response.json()

    traffic = data["flowSegmentData"]

    current_speed = traffic["currentSpeed"]
    free_flow_speed = traffic["freeFlowSpeed"]

    current_time = traffic["currentTravelTime"]
    free_flow_time = traffic["freeFlowTravelTime"]

    delay = max(0, current_time - free_flow_time)

    congestion = (
        max(0, 1 - current_speed / free_flow_speed) * 100
        if free_flow_speed > 0 else None
    )

    print("\n" + "=" * 55)
    print("LIVE TRAFFIC DATA - LONAVALA")
    print("=" * 55)

    print("API connection successful!")
    print("Latitude:", LATITUDE)
    print("Longitude:", LONGITUDE)

    print("Current speed:", current_speed, "km/h")
    print("Free-flow speed:", free_flow_speed, "km/h")

    print("Current travel time:", current_time, "seconds")
    print("Free-flow travel time:", free_flow_time, "seconds")

    print("Traffic delay:", delay, "seconds")

    if congestion is not None:
        print("Congestion:", round(congestion, 2), "%")
    else:
        print("Congestion: Unknown")

    print("Confidence:", traffic.get("confidence"))
    print("Road closure:", traffic.get("roadClosure"))

    print(
        "Collected at:",
        datetime.now(timezone.utc).isoformat()
    )

    print("=" * 55)

except requests.HTTPError as error:

    print(
        "HTTP request failed:",
        error.response.status_code
    )

except requests.RequestException as error:

    print(
        "Connection failed:",
        type(error).__name__
    )

except (KeyError, ValueError):

    print("Unexpected API response format.")
