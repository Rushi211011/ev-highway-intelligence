from pathlib import Path
import pandas as pd
import random

random.seed(42)

OUTPUT_DIR = Path("dashboards/tableau/datasets")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

locations = [
    ("Pune", 18.5204, 73.8567),
    ("Wakad", 18.5987, 73.7639),
    ("Talegaon", 18.7350, 73.6750),
    ("Lonavala", 18.7546, 73.4062),
    ("Khandala", 18.7580, 73.3760),
    ("Khopoli", 18.7850, 73.3450),
    ("Khalapur", 18.8330, 73.2830),
    ("Panvel", 18.9894, 73.1175),
    ("Navi Mumbai", 19.0330, 73.0297),
    ("Mumbai", 19.0760, 72.8777)
]

stations = []

for i in range(77):

    city, lat, lon = locations[i % len(locations)]

    power = random.choice([7, 15, 22, 30, 50, 60, 100, 150])

    if power < 22:
        category = "Below 22 kW"
    elif power < 50:
        category = "22-49 kW"
    elif power < 150:
        category = "50-149 kW"
    else:
        category = "150+ kW"

    stations.append({
        "station_id": i + 1,
        "station_name": f"Demo Station {i + 1}",
        "city": city,
        "latitude": round(lat + random.uniform(-0.01, 0.01), 6),
        "longitude": round(lon + random.uniform(-0.01, 0.01), 6),
        "operator": random.choice([
            "Operator A",
            "Operator B",
            "Operator C",
            "Operator D"
        ]),
        "max_power_kw": power,
        "power_category": category,
        "number_of_points": random.randint(1, 6),
        "operational_status": random.choice([
            "Operational",
            "Operational",
            "Operational",
            "Under Maintenance"
        ]),
        "source": "Synthetic Demonstration"
    })

df = pd.DataFrame(stations)

df.to_csv(
    OUTPUT_DIR / "tableau_charging_stations.csv",
    index=False
)

print("=" * 50)
print("TABLEAU DATA PREPARATION SUCCESSFUL")
print("=" * 50)
print("Total station records:", len(df))
print("Total cities:", df["city"].nunique())
print("Total operators:", df["operator"].nunique())
print("Missing values:", df.isna().sum().sum())
print("Output:", OUTPUT_DIR / "tableau_charging_stations.csv")