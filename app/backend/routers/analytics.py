
from fastapi import APIRouter, HTTPException

from app.backend.schemas import (
    EnergyRequest,
    ChargingRequest
)

from src.analytics.energy_consumption import (
    load_vehicle_profiles,
    calculate_energy
)

from src.analytics.effective_waiting_time import (
    calculate_charging_time,
    calculate_effective_waiting_time
)


router = APIRouter(
    prefix="/api/analytics",
    tags=["EV Analytics"]
)


@router.get("/vehicles")
def get_vehicle_profiles():

    return {
        "profiles": load_vehicle_profiles(),
        "data_type": "Illustrative vehicle profiles"
    }


@router.post("/energy")
def predict_energy(request: EnergyRequest):

    profiles = load_vehicle_profiles()

    try:

        result = calculate_energy(
            vehicle=profiles[request.vehicle],
            current_soc=request.current_soc,
            distance_km=request.distance_km,
            elevation_gain_m=request.elevation_gain_m,
            elevation_loss_m=request.elevation_loss_m,
            traffic_delay_minutes=request.traffic_delay_minutes
        )

        return {
            "status": "success",
            "model_type": "Physics-based prototype",
            "prediction": result
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


@router.post("/charging-time")
def predict_charging_time(request: ChargingRequest):

    try:

        charging = calculate_charging_time(
            battery_capacity_kwh=request.battery_capacity_kwh,
            arrival_soc=request.arrival_soc,
            target_soc=request.target_soc,
            charger_power_kw=request.charger_power_kw,
            vehicle_max_power_kw=request.vehicle_max_power_kw
        )

        timing = calculate_effective_waiting_time(
            drive_time_minutes=request.drive_time_minutes,
            detour_time_minutes=request.detour_time_minutes,
            queue_wait_minutes=request.queue_wait_minutes,
            charging_time_minutes=charging[
                "charging_time_minutes"
            ]
        )

        return {
            "status": "success",
            "model_type": "Illustrative charging model",
            "charging": charging,
            "timing": timing
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
