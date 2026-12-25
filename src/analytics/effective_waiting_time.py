
import math


def calculate_charging_time(
    battery_capacity_kwh,
    arrival_soc,
    target_soc,
    charger_power_kw,
    vehicle_max_power_kw,
    charging_efficiency=0.90,
    taper_factor=0.80
):

    values = [
        battery_capacity_kwh,
        arrival_soc,
        target_soc,
        charger_power_kw,
        vehicle_max_power_kw,
        charging_efficiency,
        taper_factor
    ]

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Inputs must be finite.")

    if not 0 <= arrival_soc <= 100:
        raise ValueError("Invalid arrival SOC.")

    if not 0 <= target_soc <= 100:
        raise ValueError("Invalid target SOC.")

    if battery_capacity_kwh <= 0:
        raise ValueError("Invalid battery capacity.")

    if charger_power_kw <= 0 or vehicle_max_power_kw <= 0:
        raise ValueError("Charging power must be positive.")

    if not 0 < charging_efficiency <= 1:
        raise ValueError("Invalid charging efficiency.")

    if not 0 < taper_factor <= 1:
        raise ValueError("Invalid taper factor.")

    # Battery energy required
    energy_required = (
        battery_capacity_kwh
        * max(0, target_soc - arrival_soc)
        / 100
    )

    # Vehicle and charger power limitations
    effective_power = (
        min(charger_power_kw, vehicle_max_power_kw)
        * charging_efficiency
        * taper_factor
    )

    charging_time = (
        energy_required / effective_power
    ) * 60

    return {
        "energy_required_kwh": round(energy_required, 3),
        "effective_power_kw": round(effective_power, 3),
        "charging_time_minutes": round(charging_time, 2)
    }


def calculate_effective_waiting_time(
    drive_time_minutes,
    detour_time_minutes,
    queue_wait_minutes,
    charging_time_minutes
):

    values = [
        drive_time_minutes,
        detour_time_minutes,
        queue_wait_minutes,
        charging_time_minutes
    ]

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Missing or invalid time values.")

    if any(v < 0 for v in values):
        raise ValueError("Time values cannot be negative.")

    completion_time = (
        drive_time_minutes
        + queue_wait_minutes
        + charging_time_minutes
    )

    effective_wait = (
        detour_time_minutes
        + queue_wait_minutes
        + charging_time_minutes
    )

    return {
        "drive_time_minutes": round(drive_time_minutes, 2),
        "detour_time_minutes": round(detour_time_minutes, 2),
        "queue_wait_minutes": round(queue_wait_minutes, 2),
        "charging_time_minutes": round(charging_time_minutes, 2),
        "time_until_charging_completed": round(completion_time, 2),
        "effective_waiting_time_minutes": round(effective_wait, 2)
    }


def main():

    print("=" * 60)
    print("EFFECTIVE WAITING TIME ENGINE")
    print("=" * 60)

    charging = calculate_charging_time(
        battery_capacity_kwh=45,
        arrival_soc=15,
        target_soc=80,
        charger_power_kw=60,
        vehicle_max_power_kw=50
    )

    waiting = calculate_effective_waiting_time(
        drive_time_minutes=20,
        detour_time_minutes=8,
        queue_wait_minutes=15,
        charging_time_minutes=charging["charging_time_minutes"]
    )

    print("\nCHARGING ANALYSIS")

    for key, value in charging.items():
        print(f"{key:40}: {value}")

    print("\nWAITING TIME ANALYSIS")

    for key, value in waiting.items():
        print(f"{key:40}: {value}")

    print("\nEffective waiting time calculation completed.")


if __name__ == "__main__":
    main()
