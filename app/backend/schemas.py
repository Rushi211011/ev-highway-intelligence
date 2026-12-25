
from pydantic import BaseModel, Field
from typing import Literal


class EnergyRequest(BaseModel):

    vehicle: Literal[
        "compact_ev",
        "standard_ev",
        "long_range_ev"
    ] = "standard_ev"

    current_soc: float = Field(
        default=35, ge=0, le=100
    )

    distance_km: float = Field(
        default=65, ge=0, le=1000
    )

    elevation_gain_m: float = Field(
        default=0, ge=0
    )

    elevation_loss_m: float = Field(
        default=0, ge=0
    )

    traffic_delay_minutes: float = Field(
        default=0, ge=0
    )


class ChargingRequest(BaseModel):

    battery_capacity_kwh: float = Field(
        default=45, gt=0
    )

    arrival_soc: float = Field(
        default=15, ge=0, le=100
    )

    target_soc: float = Field(
        default=80, ge=0, le=100
    )

    charger_power_kw: float = Field(
        default=50, gt=0
    )

    vehicle_max_power_kw: float = Field(
        default=50, gt=0
    )

    drive_time_minutes: float = Field(
        default=20, ge=0
    )

    detour_time_minutes: float = Field(
        default=8, ge=0
    )

    queue_wait_minutes: float = Field(
        default=15, ge=0
    )

class RecommendationRequest(BaseModel):

    vehicle: Literal[
        "compact_ev",
        "standard_ev",
        "long_range_ev"
    ] = "standard_ev"

    current_soc: float = Field(
        default=35, ge=0, le=100
    )

    target_soc: float = Field(
        default=80, gt=0, le=100
    )

    assumed_charger_power_kw: float = Field(
        default=50, gt=0, le=350
    )

    allow_stale: bool = False

    limit: int = Field(
        default=5, ge=1, le=20
    )
