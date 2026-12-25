
import json
import math
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROFILE_PATH = PROJECT_ROOT / "config" / "vehicle_profiles.json"

GRAVITY = 9.81
JOULES_PER_KWH = 3_600_000


def load_vehicle_profiles():
    with open(PROFILE_PATH, "r") as file:
        return json.load(file)


def calculate_energy(
    vehicle,
    current_soc,
    distance_km,
    elevation_gain_m=0,
    elevation_loss_m=0,
    traffic_delay_minutes=0
):
    inputs = [
        current_soc,
        distance_km,
        elevation_gain_m,
        elevation_loss_m,
        traffic_delay_minutes
    ]

    if not all(math.isfinite(value) for value in inputs):
        raise ValueError("Inputs must be finite numbers.")

    if not 0 <= current_soc <= 100:
        raise ValueError("Battery SOC must be between 0 and 100.")

    if any(value < 0 for value in inputs[1:]):
        raise ValueError("Distance, elevation and delay cannot be negative.")

    capacity = vehicle["battery_capacity_kwh"]
    mass = vehicle["vehicle_mass_kg"]
    consumption = vehicle["base_consumption_kwh_per_km"]
    efficiency = vehicle["drivetrain_efficiency"]
    regen_efficiency = vehicle["regenerative_efficiency"]
    auxiliary_power = vehicle["auxiliary_power_kw"]
    reserve_soc = vehicle["minimum_soc_percent"]

    if capacity <= 0 or mass <= 0 or consumption <= 0:
        raise ValueError("Invalid vehicle specifications.")

    if not 0 < efficiency <= 1:
        raise ValueError("Invalid drivetrain efficiency.")

    if not 0 <= regen_efficiency <= 1:
        raise ValueError("Invalid regenerative efficiency.")

    if auxiliary_power < 0 or not 0 <= reserve_soc <= 100:
        raise ValueError("Invalid auxiliary power or reserve SOC.")

    # 1. Current battery energy
    available_energy = capacity * current_soc / 100

    # 2. Minimum battery reserve
    reserve_energy = capacity * reserve_soc / 100

    # 3. Base driving energy
    base_energy = distance_km * consumption

    # 4. Additional uphill energy
    uphill_energy = (
        mass * GRAVITY * elevation_gain_m
    ) / (JOULES_PER_KWH * efficiency)

    # 5. Potential regenerative braking recovery
    regenerative_energy = (
        mass * GRAVITY * elevation_loss_m
        * regen_efficiency
    ) / JOULES_PER_KWH

    # 6. Additional auxiliary energy during traffic delays
    traffic_energy = (
        auxiliary_power * traffic_delay_minutes / 60
    )

    # 7. Total estimated energy
    gross_energy = (
        base_energy + uphill_energy + traffic_energy
    )

    regenerative_energy = min(
        regenerative_energy,
        gross_energy
    )

    total_energy = gross_energy - regenerative_energy

    # 8. Remaining battery energy
    remaining_energy = available_energy - total_energy

    # 9. Predicted arrival battery percentage
    arrival_soc = remaining_energy / capacity * 100

    # 10. Remaining flat-road range with reserve
    remaining_range = max(
        0,
        (remaining_energy - reserve_energy) / consumption
    )

    # 11. Reachability classification
    if remaining_energy < 0:
        status = "UNREACHABLE"
    elif remaining_energy < reserve_energy:
        status = "BELOW_RESERVE"
    else:
        status = "WITHIN_RESERVE_MODEL"

    return {
        "vehicle_name": vehicle["vehicle_name"],
        "distance_km": round(distance_km, 3),
        "current_soc_percent": current_soc,
        "available_energy_kwh": round(available_energy, 3),
        "reserve_energy_kwh": round(reserve_energy, 3),
        "base_energy_kwh": round(base_energy, 3),
        "uphill_energy_kwh": round(uphill_energy, 3),
        "regenerative_energy_kwh": round(regenerative_energy, 3),
        "traffic_energy_kwh": round(traffic_energy, 3),
        "total_energy_kwh": round(total_energy, 3),
        "remaining_energy_kwh": round(max(0, remaining_energy), 3),
        "energy_shortfall_kwh": round(max(0, -remaining_energy), 3),
        "arrival_soc_percent": round(max(0, arrival_soc), 2),
        "remaining_range_km": round(remaining_range, 2),
        "reachability_status": status
    }


def main():
    profiles = load_vehicle_profiles()

    print("=" * 60)
    print("EV ENERGY CONSUMPTION AND RANGE ENGINE")
    print("=" * 60)

    result = calculate_energy(
        vehicle=profiles["standard_ev"],
        current_soc=35,
        distance_km=65,
        elevation_gain_m=300,
        elevation_loss_m=150,
        traffic_delay_minutes=20
    )

    print("\nENERGY CONSUMPTION SUMMARY")
    print("-" * 60)

    for key, value in result.items():
        label = key.replace("_", " ").title()
        print(f"{label:35}: {value}")

    print("-" * 60)
    print("Energy estimation completed successfully.")
    print("Model: Physics-based illustrative estimation")


if __name__ == "__main__":
    main()
