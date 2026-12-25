import logging
import subprocess

from app.backend.schemas import RecommendationRequest

from app.backend.services.recommendation_service import (
    generate_recommendations
)
import json
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from fastapi import APIRouter, HTTPException, Query


router = APIRouter(
    prefix="/api/recommendations",
    tags=["Route Recommendations"]
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DATA_DIR = PROJECT_ROOT / "data" / "processed"


@router.get("/")
def get_recommendations(
    limit: int = Query(default=5, ge=1, le=100)
):

    path = DATA_DIR / "final_recommendations.csv"

    if not path.exists():

        raise HTTPException(
            status_code=404,
            detail="Recommendation pipeline has not been executed."
        )

    df = pd.read_csv(path)

    records = json.loads(
        df.head(limit).to_json(orient="records")
    )

    return {
        "status": "success",
        "count": len(records),
        "recommendation_type": "DEMO_ONLY",
        "data_type": "Previously generated recommendations",
        "file_updated_at": datetime.fromtimestamp(
            path.stat().st_mtime,
            tz=timezone.utc
        ).isoformat(),
        "recommendations": records
    }


@router.get("/reachability")
def get_reachability():

    path = DATA_DIR / "station_reachability_latest.csv"

    if not path.exists():

        raise HTTPException(
            status_code=404,
            detail="Reachability analysis has not been executed."
        )

    df = pd.read_csv(path)

    return {
        "count": len(df),
        "model_type": "PROVISIONAL",
        "stations": json.loads(
            df.to_json(orient="records")
        )
    }

@router.post("/generate")
def generate_dynamic_recommendations(
    request: RecommendationRequest
):

    try:

        return generate_recommendations(request)

    except subprocess.TimeoutExpired:

        raise HTTPException(
            status_code=504,
            detail="Recommendation calculation timed out."
        )

    except FileNotFoundError:

        raise HTTPException(
            status_code=503,
            detail="Required analytics datasets unavailable."
        )

    except Exception:

        logging.exception(
            "Dynamic recommendation generation failed."
        )

        raise HTTPException(
            status_code=500,
            detail="Recommendation pipeline failed."
        )
