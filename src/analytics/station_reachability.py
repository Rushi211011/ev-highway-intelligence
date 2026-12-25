
import argparse
import pandas as pd

from database.connection import get_connection

from src.analytics.energy_consumption import (
    load_vehicle_profiles,
    calculate_energy
)


def simulate_journey(
    vehicle,
    current_soc,
    segments
):
    soc = current_soc
    minimum_soc = current_soc
    total_energy = 0
    completed_distance = 0
    status = "WITHIN_RESERVE_MODEL"

    for segment in segments:

        result = calculate_energy(
            vehicle=vehicle,
            current_soc=soc,
            distance_km=segment["distance_km"],
            elevation_gain_m=segment.get("gain_m", 0),
            elevation_loss_m=segment.get("loss_m", 0),
            traffic_delay_minutes=segment.get("delay_minutes", 0)
        )

        total_energy += result["total_energy_kwh"]

        soc = result["arrival_soc_percent"]
        minimum_soc = min(minimum_soc, soc)

        if result["reachability_status"] == "UNREACHABLE":
            status = "UNREACHABLE"
            break

        completed_distance += segment["distance_km"]

        if result["reachability_status"] == "BELOW_RESERVE":
            status = "BELOW_RESERVE"

    if (
        status != "UNREACHABLE"
        and minimum_soc < vehicle["minimum_soc_percent"]
    ):
        status = "BELOW_RESERVE"

    return {
        "estimated_energy_kwh": round(total_energy, 3),
        "arrival_soc_percent": soc,
        "minimum_soc_percent": minimum_soc,
        "completed_distance_km": round(completed_distance, 3),
        "reachability_status": status
    }


def build_segments(
    elevation,
    station_position_km,
    driving_distance_km,
    traffic_delay_minutes
):
    if station_position_km < 0 or driving_distance_km < 0:
        raise ValueError("Distances cannot be negative.")

    if traffic_delay_minutes < 0:
        raise ValueError("Traffic delay cannot be negative.")

    if station_position_km > elevation[
        "distance_along_route_km"
    ].max():
        raise ValueError("Station outside elevation coverage.")

    segments = []

    for index in range(1, len(elevation)):

        previous = elevation.iloc[index - 1]
        current = elevation.iloc[index]

        start = previous["distance_along_route_km"]
        end = current["distance_along_route_km"]

        if start >= station_position_km:
            break

        full_distance = end - start

        if full_distance <= 0:
            continue

        distance = min(
            end, station_position_km
        ) - start

        fraction = distance / full_distance

        change = (
            current["adjusted_elevation_change_m"]
            * fraction
        )

        segments.append({
            "distance_km": distance,
            "gain_m": max(0, change),
            "loss_m": max(0, -change)
        })

    # Reconcile approximate route segments with
    # the routed distance to the charging station.
    route_distance = sum(
        item["distance_km"] for item in segments
    )

    if route_distance > driving_distance_km:
        raise ValueError(
            "Projected route exceeds routed driving distance."
        )

    extra_distance = driving_distance_km - route_distance

    if extra_distance > 0:
        segments.append({
            "distance_km": extra_distance,
            "gain_m": 0,
            "loss_m": 0
        })

    for segment in segments:
        segment["delay_minutes"] = (
            traffic_delay_minutes
            * segment["distance_km"]
            / driving_distance_km
            if driving_distance_km > 0
            else 0
        )

    if not segments:
        segments.append({
            "distance_km": 0,
            "gain_m": 0,
            "loss_m": 0,
            "delay_minutes": traffic_delay_minutes
        })

    return segments


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--vehicle",
        default="standard_ev"
    )

    parser.add_argument(
        "--soc",
        type=float,
        default=35
    )

    args = parser.parse_args()

    profiles = load_vehicle_profiles()

    if args.vehicle not in profiles:
        raise ValueError("Unknown vehicle profile.")

    if not 0 <= args.soc <= 100:
        raise ValueError("SOC must be between 0 and 100.")

    vehicle = profiles[args.vehicle]

    elevation = pd.read_csv(
        "data/processed/validated_elevation.csv"
    )

    route_id = int(elevation["route_id"].iloc[0])

    connection = get_connection()

    try:
        query = """
            SELECT DISTINCT ON (d.station_id)
                d.station_id,
                d.distance_to_station_km,
                d.time_to_station_minutes,
                d.additional_distance_km,
                d.additional_time_minutes,
                d.traffic_delay_minutes,
                c.position_along_route_km
            FROM public.station_detours d
            JOIN public.route_charging_candidates c
                ON d.station_id = c.station_id
                AND d.route_id = c.route_id
            WHERE d.route_id = %s
            ORDER BY d.station_id, d.collected_at DESC
        """

        stations = pd.read_sql_query(
            query,
            connection,
            params=(route_id,)
        )

        if stations.empty:
            raise ValueError("No matching station detours found.")

        results = []
        rejected = []

        for _, station in stations.iterrows():

            try:
                required = [
                    "position_along_route_km",
                    "distance_to_station_km",
                    "traffic_delay_minutes"
                ]

                if station[required].isna().any():
                    raise ValueError("Missing route or traffic data.")

                segments = build_segments(
                    elevation=elevation,
                    station_position_km=float(
                        station["position_along_route_km"]
                    ),
                    driving_distance_km=float(
                        station["distance_to_station_km"]
                    ),
                    traffic_delay_minutes=float(
                        station["traffic_delay_minutes"]
                    )
                )

                result = simulate_journey(
                    vehicle,
                    args.soc,
                    segments
                )

                results.append({
                    **station.to_dict(),
                    **result,
                    "route_id": route_id,
                    "vehicle": args.vehicle,
                    "starting_soc_percent": args.soc,
                    "model_confidence": "PROVISIONAL"
                })

            except ValueError as error:
                rejected.append({
                    "station_id": station["station_id"],
                    "reason": str(error)
                })

        output = pd.DataFrame(results)

        print("\nCHARGING STATION REACHABILITY")
        print("=" * 60)
        print("Vehicle:", vehicle["vehicle_name"])
        print("Starting SOC:", args.soc, "%")
        print("Total candidates:", len(stations))
        print("Analysed candidates:", len(results))
        print("Rejected candidates:", len(rejected))

        if not output.empty:

            output = output.sort_values(
                "distance_to_station_km"
            )

            print("\nREACHABILITY SUMMARY")
            print(
                output["reachability_status"].value_counts()
            )

            print("\nSTATION RESULTS")

            columns = [
                "station_id",
                "distance_to_station_km",
                "estimated_energy_kwh",
                "arrival_soc_percent",
                "reachability_status"
            ]

            print(
                output[columns].to_string(index=False)
            )

        output.to_csv(
            "data/processed/station_reachability_latest.csv",
            index=False
        )

        pd.DataFrame(
            rejected,
            columns=["station_id", "reason"]
        ).to_csv(
            "data/processed/reachability_rejected.csv",
            index=False
        )

        print("\nReachability analysis completed.")
        print("Results saved successfully.")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
