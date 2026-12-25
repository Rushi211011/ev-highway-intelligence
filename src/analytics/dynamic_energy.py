
import json
import math

from src.analytics.energy_consumption import (
    load_vehicle_profiles,
    calculate_energy
)

from src.ingestion.geocoding import search_locations
from src.ingestion.dynamic_route import (
    calculate_route,
    select_location
)

from src.ingestion.dynamic_elevation import (
    calculate_dynamic_elevation,
    json_converter
)


def calculate_dynamic_energy(
    elevation_result,
    vehicle_key="standard_ev",
    current_soc=65,
    traffic_delay_minutes=0
):

    profiles = load_vehicle_profiles()

    if vehicle_key not in profiles:
        raise ValueError("Unknown vehicle profile.")

    if not math.isfinite(current_soc) or not 0 <= current_soc <= 100:
        raise ValueError("Battery percentage must be between 0 and 100.")

    if not math.isfinite(traffic_delay_minutes) or traffic_delay_minutes < 0:
        raise ValueError("Invalid traffic delay.")

    vehicle = profiles[vehicle_key]

    points = elevation_result["points"]

    if len(points) < 2:
        raise ValueError("Insufficient elevation points.")

    capacity = vehicle["battery_capacity_kwh"]
    reserve_soc = vehicle["minimum_soc_percent"]

    total_distance = float(
        points[-1]["distance_along_route_km"]
    )

    if total_distance <= 0:
        raise ValueError("Invalid route distance.")

    total_energy = 0.0
    total_base_energy = 0.0
    total_uphill_energy = 0.0
    total_regenerative_energy = 0.0
    total_traffic_energy = 0.0

    soc = float(current_soc)
    minimum_soc = soc

    warning_count = 0
    reserve_breach_km = None
    depletion_km = None

    battery_profile = [{
        "distance_km": 0.0,
        "elevation_m": float(points[0]["elevation_m"]),
        "battery_soc_percent": round(soc, 2),
        "energy_consumed_kwh": 0.0
    }]

    for index in range(1, len(points)):

        previous = points[index - 1]
        current = points[index]

        start = float(previous["distance_along_route_km"])
        end = float(current["distance_along_route_km"])

        distance = end - start

        if distance <= 0:
            continue

        elevation_change = float(
            current["elevation_change_m"]
        )

        gradient_warning = bool(
            current.get("gradient_quality_warning", False)
        )

        # Provisional fallback for unreliable terrain:
        # ignore the flagged elevation adjustment.
        if gradient_warning:
            warning_count += 1
            elevation_change = 0.0

        gain = max(0.0, elevation_change)
        loss = max(0.0, -elevation_change)

        delay = (
            traffic_delay_minutes
            * distance
            / total_distance
        )

        result = calculate_energy(
            vehicle=vehicle,
            current_soc=max(0.0, soc),
            distance_km=distance,
            elevation_gain_m=gain,
            elevation_loss_m=loss,
            traffic_delay_minutes=delay
        )

        segment_energy = result["total_energy_kwh"]

        total_energy += segment_energy
        total_base_energy += result["base_energy_kwh"]
        total_uphill_energy += result["uphill_energy_kwh"]
        total_regenerative_energy += result[
            "regenerative_energy_kwh"
        ]
        total_traffic_energy += result["traffic_energy_kwh"]

        previous_soc = soc

        soc -= segment_energy / capacity * 100

        minimum_soc = min(minimum_soc, soc)

        if soc < reserve_soc and reserve_breach_km is None:

            if previous_soc <= reserve_soc:
                reserve_breach_km = start
            else:
                fraction = (
                    (previous_soc - reserve_soc)
                    / (previous_soc - soc)
                )

                reserve_breach_km = start + fraction * distance

        if soc < 0 and depletion_km is None:

            fraction = (
                previous_soc / (previous_soc - soc)
                if previous_soc > 0 else 0
            )

            depletion_km = start + fraction * distance

        battery_profile.append({
            "distance_km": round(end, 3),
            "elevation_m": float(current["elevation_m"]),
            "battery_soc_percent": round(max(0.0, soc), 2),
            "energy_consumed_kwh": round(total_energy, 3),
            "gradient_quality_warning": gradient_warning,
            "battery_depleted": soc < 0
        })

    available_energy = capacity * current_soc / 100
    reserve_energy = capacity * reserve_soc / 100

    additional_energy = max(
        0.0,
        total_energy + reserve_energy - available_energy
    )

    if minimum_soc < 0:
        status = "CHARGING_REQUIRED"
    elif minimum_soc < reserve_soc:
        status = "BELOW_RESERVE"
    else:
        status = "WITHIN_RESERVE_MODEL"

    if current_soc < reserve_soc:
        reserve_breach_km = 0.0

    return {
        "summary": {
            "vehicle": vehicle["vehicle_name"],
            "vehicle_profile": vehicle_key,
            "route_distance_km": round(total_distance, 3),
            "battery_capacity_kwh": capacity,
            "starting_soc_percent": current_soc,
            "minimum_reserve_percent": reserve_soc,
            "available_energy_kwh": round(available_energy, 3),
            "reserve_energy_kwh": round(reserve_energy, 3),
            "base_energy_kwh": round(total_base_energy, 3),
            "uphill_energy_kwh": round(total_uphill_energy, 3),
            "regenerative_energy_kwh": round(
                total_regenerative_energy, 3
            ),
            "traffic_energy_kwh": round(total_traffic_energy, 3),
            "total_energy_kwh": round(total_energy, 3),
            "additional_energy_required_kwh": round(
                additional_energy, 3
            ),
            "arrival_soc_percent": round(max(0.0, soc), 2),
            "minimum_soc_percent": round(
                max(0.0, minimum_soc), 2
            ),
            "reserve_breach_distance_km": (
                round(reserve_breach_km, 2)
                if reserve_breach_km is not None else None
            ),
            "battery_depletion_distance_km": (
                round(depletion_km, 2)
                if depletion_km is not None else None
            ),
            "charging_required": minimum_soc < reserve_soc,
            "journey_status": status,
            "gradient_warning_count": warning_count,
            "model_confidence": "PROVISIONAL",
            "model_type": "Physics-based energy estimation"
        },
        "battery_profile": battery_profile
    }


def main():

    print("=" * 60)
    print("EV HIGHWAY INTELLIGENCE")
    print("DYNAMIC ENERGY CONSUMPTION ENGINE")
    print("=" * 60)

    try:

        origin = select_location("departure")
        destination = select_location("destination")

        profiles = load_vehicle_profiles()

        print("\nAvailable vehicle profiles:")

        for key, profile in profiles.items():
            print(key, "-", profile["vehicle_name"])

        vehicle_key = input(
            "\nEnter vehicle profile [standard_ev]: "
        ).strip() or "standard_ev"

        current_soc = float(
            input("Enter current battery percentage: ")
        )

        print("\nGenerating route...")

        route = calculate_route(origin, destination)

        print("\nCollecting elevation data...")

        elevation = calculate_dynamic_elevation(route)

        print("\nCalculating battery consumption...")

        result = calculate_dynamic_energy(
            elevation_result=elevation,
            vehicle_key=vehicle_key,
            current_soc=current_soc,
            traffic_delay_minutes=0
        )

        print("\n" + "=" * 60)
        print("DYNAMIC ENERGY SUMMARY")
        print("=" * 60)

        print(json.dumps(
            result["summary"],
            indent=4,
            default=json_converter
        ))

        print("\nFIRST 5 BATTERY PROFILE POINTS")

        print(json.dumps(
            result["battery_profile"][:5],
            indent=4,
            default=json_converter
        ))

        print("\n" + "=" * 60)
        print("DYNAMIC ENERGY ANALYSIS COMPLETED")
        print("=" * 60)

    except (ValueError, RuntimeError, KeyError, TypeError) as error:

        print("ERROR:", error)


if __name__ == "__main__":
    main()
