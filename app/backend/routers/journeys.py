from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from src.ingestion.geocoding import search_locations
from src.ingestion.dynamic_route import calculate_route

from src.ingestion.dynamic_elevation import (
    calculate_dynamic_elevation,
    json_converter
)

import json
router = APIRouter(
    prefix="/api/journeys",
    tags=["Dynamic Journey Planning"]
)


class LocationSearchRequest(BaseModel):

    query: str = Field(min_length=2, max_length=200)
    limit: int = Field(default=5, ge=1, le=10)


class Location(BaseModel):

    location_name: str = Field(
        min_length=1,
        max_length=300
    )

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class JourneyRequest(BaseModel):

    origin: Location
    destination: Location


@router.post("/locations")
def get_locations(
    request: LocationSearchRequest,
    response: Response
):

    response.headers["Cache-Control"] = "no-store"

    try:
        locations = search_locations(
            request.query,
            request.limit
        )

        return {
            "status": "success",
            "count": len(locations),
            "locations": locations
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from None

    except RuntimeError as error:

        raise HTTPException(
            status_code=502,
            detail=str(error)
        ) from None


@router.post("/route")
def generate_route(
    request: JourneyRequest,
    response: Response
):

    response.headers["Cache-Control"] = "no-store"

    try:
        result = calculate_route(
            request.origin.model_dump(),
            request.destination.model_dump()
        )

        return {
            "status": "success",
            "route": result
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from None

    except (RuntimeError, KeyError):

        raise HTTPException(
            status_code=502,
            detail="Unable to calculate the requested route."
        ) from None
    
@router.post("/elevation")
def generate_dynamic_elevation(
    request: JourneyRequest,
    response: Response
):

    response.headers["Cache-Control"] = "no-store"

    try:

        route = calculate_route(
            request.origin.model_dump(),
            request.destination.model_dump()
        )

        elevation = calculate_dynamic_elevation(route)

        result = json.loads(
            json.dumps(
                elevation,
                default=json_converter,
                allow_nan=False
            )
        )

        return {
            "status": "success",
            "elevation": result
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from None

    except (RuntimeError, KeyError, TypeError):

        raise HTTPException(
            status_code=502,
            detail="Unable to calculate dynamic elevation."
        ) from None


from typing import Literal
import logging
import requests

from app.backend.services.journey_service import plan_journey
import os

from uuid import UUID

from app.backend.services.journey_refresh_service import (
    refresh_journey
)

from app.backend.services.journey_state import (
    journey_state,
    JourneyNotFoundError,
    JourneyCapacityError,
    RefreshInProgressError,
    RefreshCooldownError
)
logger = logging.getLogger(__name__)


class JourneyPlanRequest(JourneyRequest):

    vehicle_key: Literal[
        "compact_ev",
        "standard_ev",
        "long_range_ev"
    ] = "standard_ev"

    current_soc: float = Field(
        default=65,
        ge=0,
        le=100,
        allow_inf_nan=False
    )


@router.post("/plan")
def generate_journey_plan(
    request: JourneyPlanRequest,
    response: Response
):

    response.headers["Cache-Control"] = "no-store"

    try:

        result = plan_journey(
            origin=request.origin.model_dump(),
            destination=request.destination.model_dump(),
            vehicle_key=request.vehicle_key,
            current_soc=request.current_soc
        )

        if os.getenv("ENABLE_JOURNEY_REFRESH", "false").lower() == "true":

            try:
                return journey_state.create(result)

            except (JourneyCapacityError, ValueError):
                result["metadata"]["limitations"].append(
                    "Journey refresh is unavailable for this plan."
                )

        return result

    except requests.Timeout:

        raise HTTPException(
            status_code=504,
            detail="External data provider timed out."
        ) from None

    except requests.RequestException:

        raise HTTPException(
            status_code=502,
            detail="External data provider unavailable."
        ) from None

    except ValueError:

        raise HTTPException(
            status_code=400,
            detail="Invalid journey input or data."
        ) from None

    except (RuntimeError, KeyError, TypeError) as error:

        logger.error(
            "Journey planning failed: %s",
            type(error).__name__
        )

        raise HTTPException(
            status_code=502,
            detail="Unable to complete journey planning."
        ) from None
class JourneyRefreshRequest(BaseModel):

    journey_id: UUID


@router.post("/refresh")
def refresh_journey_plan(
    request: JourneyRefreshRequest,
    response: Response
):

    response.headers["Cache-Control"] = "no-store"

    if os.getenv(
        "ENABLE_JOURNEY_REFRESH", "false"
    ).lower() != "true":

        raise HTTPException(
            status_code=503,
            detail="Journey refresh is currently disabled."
        )

    journey_id = str(request.journey_id)

    # STEP 1: Validate the refresh request.

    try:

        existing_journey = journey_state.begin_refresh(
            journey_id
        )

    except JourneyNotFoundError:

        raise HTTPException(
            status_code=404,
            detail=(
                "Journey not found or expired. "
                "Please generate a new journey."
            )
        ) from None

    except RefreshInProgressError:

        raise HTTPException(
            status_code=409,
            detail="A refresh is already in progress."
        ) from None

    except RefreshCooldownError as error:

        raise HTTPException(
            status_code=429,
            detail=(
                f"Please wait {error.retry_after} "
                "seconds before refreshing again."
            ),
            headers={
                "Retry-After": str(error.retry_after)
            }
        ) from None

    # STEP 2: Refresh the existing journey.

    try:

        updated_journey = refresh_journey(
            existing_journey
        )

        # STEP 3: Save the updated journey state.

        result = journey_state.complete_refresh(
            journey_id,
            updated_journey
        )

        return result

    except JourneyNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Journey expired during refresh."
        ) from None

    except requests.Timeout:

        raise HTTPException(
            status_code=504,
            detail="External data provider timed out."
        ) from None

    except requests.RequestException:

        raise HTTPException(
            status_code=502,
            detail="External data provider unavailable."
        ) from None

    except ValueError:

        raise HTTPException(
            status_code=400,
            detail=(
                "Unable to refresh this journey. "
                "Generate a new journey plan."
            )
        ) from None

    except (RuntimeError, KeyError, TypeError) as error:

        logger.error(
            "Journey refresh failed: %s",
            type(error).__name__
        )

        raise HTTPException(
            status_code=502,
            detail="Unable to complete journey refresh."
        ) from None

    finally:

        journey_state.cancel_refresh(journey_id)