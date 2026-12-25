
import os
import requests

from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("OPEN_CHARGE_MAP_API_KEY")

if not api_key:
    raise SystemExit("ERROR: API key not found in .env")

url = "https://api.openchargemap.io/v3/poi/"

params = {
    "output": "json",
    "countrycode": "IN",
    "latitude": 18.5204,
    "longitude": 73.8567,
    "distance": 15,
    "distanceunit": "KM",
    "maxresults": 5
}

headers = {
    "X-API-Key": api_key
}

try:
    response = requests.get(
        url,
        params=params,
        headers=headers,
        timeout=30
    )

    print("HTTP Status Code:", response.status_code)

    response.raise_for_status()

    stations = response.json()

    print("API connection successful!")
    print("Total stations received:", len(stations))

    print("\nCharging stations near Pune:")
    print("-" * 50)

    for station in stations:
        address = station.get("AddressInfo") or {}

        print("Station ID:", station.get("ID"))
        print("Name:", address.get("Title"))
        print("Latitude:", address.get("Latitude"))
        print("Longitude:", address.get("Longitude"))
        print("-" * 50)

except requests.RequestException as error:
    print("API connection failed:", error)
