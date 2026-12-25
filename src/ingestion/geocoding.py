import os
import sys
import json
import requests

from pathlib import Path
from urllib.parse import quote
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("TOMTOM_API_KEY")

GEOCODING_URL = "https://api.tomtom.com/search/2/geocode"


def search_locations(query: str, limit: int = 5):

    query = query.strip()

    if len(query) < 2 or len(query) > 200:
        raise ValueError("Enter a valid city or address.")

    if not 1 <= limit <= 10:
        raise ValueError("Limit must be between 1 and 10.")

    if not API_KEY:
        raise RuntimeError("TomTom API key is missing.")

    encoded_query = quote(query, safe="")

    url = f"{GEOCODING_URL}/{encoded_query}.json"

    params = {
        "key": API_KEY,
        "countrySet": "IN",
        "limit": limit,
        "language": "en-GB"
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=20
        )

        response.raise_for_status()
        data = response.json()

    except requests.HTTPError as error:
        status = error.response.status_code

        raise RuntimeError(
            f"Geocoding API returned HTTP {status}."
        ) from None

    except (requests.RequestException, ValueError):
        raise RuntimeError(
            "Geocoding API request failed."
        ) from None

    locations = []

    for result in data.get("results", []):

        address = result.get("address", {})
        position = result.get("position", {})

        latitude = position.get("lat")
        longitude = position.get("lon")

        if latitude is None or longitude is None:
            continue

        locations.append({
            "location_name": address.get(
                "freeformAddress", query
            ),
            "latitude": latitude,
            "longitude": longitude,
            "city": address.get("municipality"),
            "state": address.get("countrySubdivision"),
            "country": address.get("country"),
            "source": "TomTom"
        })

    return locations


def main():

    query = " ".join(sys.argv[1:]).strip()

    if not query:
        query = input("Enter a location: ")

    try:
        locations = search_locations(query)

        if not locations:
            print("No matching locations found.")
            return

        print("=" * 50)
        print("GEOCODING SUCCESSFUL")
        print("=" * 50)

        print(json.dumps(
            locations,
            indent=4,
            ensure_ascii=False
        ))

    except (ValueError, RuntimeError) as error:
        print("ERROR:", error)
        sys.exit(1)


if __name__ == "__main__":
    main()