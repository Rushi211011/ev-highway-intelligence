
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_FILE = (
    BASE_DIR / "data" / "processed"
    / "route_elevation_latest.csv"
)

OUTPUT_DIR = BASE_DIR / "dashboards"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

df = pd.read_csv(DATA_FILE)

plt.figure(figsize=(14, 6))

plt.plot(
    df["distance_along_route_km"],
    df["elevation_m"],
    color="#15803d",
    linewidth=2
)

plt.fill_between(
    df["distance_along_route_km"],
    df["elevation_m"],
    color="#86efac",
    alpha=0.4
)

plt.title(
    "Pune-Mumbai Route Elevation Profile",
    fontsize=16,
    fontweight="bold"
)

plt.xlabel("Distance Along Route (km)")

plt.ylabel("Elevation Above Sea Level (m)")

plt.grid(alpha=0.25)

plt.figtext(
    0.5,
    0.01,
    "Source: Open-Meteo / Copernicus DEM GLO-90",
    ha="center",
    fontsize=9
)

plt.tight_layout(rect=[0, 0.04, 1, 1])

output_file = (
    OUTPUT_DIR / "route_elevation_profile.png"
)

plt.savefig(
    output_file,
    dpi=300,
    bbox_inches="tight"
)

print("Elevation graph saved:", output_file)

plt.show()
