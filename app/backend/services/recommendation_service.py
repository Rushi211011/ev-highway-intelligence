
import json
import subprocess
import sys
import tempfile
import shutil
import os

from pathlib import Path
from datetime import datetime, timezone

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def run_module(module, arguments, workspace):

    environment = os.environ.copy()

    existing_path = environment.get("PYTHONPATH", "")

    environment["PYTHONPATH"] = os.pathsep.join(
        filter(None, [str(PROJECT_ROOT), existing_path])
    )

    result = subprocess.run(
        [sys.executable, "-m", module, *arguments],
        cwd=workspace,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120
    )

    if result.returncode != 0:

        raise RuntimeError(
            f"Pipeline stage failed: {module}"
        )

    return result.stdout


def generate_recommendations(request):

    started_at = datetime.now(timezone.utc)

    # Each request receives its own temporary workspace.
    # This prevents concurrent requests from overwriting
    # each other's recommendation CSV files.

    with tempfile.TemporaryDirectory(
        prefix="ev_recommendation_"
    ) as temporary_directory:

        workspace = Path(temporary_directory)

        processed = workspace / "data" / "processed"

        processed.mkdir(parents=True)

        # Copy the existing validated elevation dataset.

        elevation_source = (
            PROJECT_ROOT
            / "data"
            / "processed"
            / "validated_elevation.csv"
        )

        if not elevation_source.exists():

            raise FileNotFoundError(
                "Validated elevation dataset unavailable."
            )

        shutil.copy2(
            elevation_source,
            processed / "validated_elevation.csv"
        )

        # Stage 1: Battery reachability

        run_module(
            "src.analytics.station_reachability",
            [
                "--vehicle", request.vehicle,
                "--soc", str(request.current_soc)
            ],
            workspace
        )

        # Stage 2: Charging station ranking

        ranking_arguments = [
            "--target-soc", str(request.target_soc),
            "--assumed-power",
            str(request.assumed_charger_power_kw)
        ]

        if request.allow_stale:
            ranking_arguments.append("--allow-stale")

        run_module(
            "src.recommendation.rank_charging_stations",
            ranking_arguments,
            workspace
        )

        # Stage 3: Destination reachability

        run_module(
            "src.recommendation.dynamic_rerouting",
            [
                "--top", str(request.limit)
            ],
            workspace
        )

        result_path = (
            processed / "final_recommendations.csv"
        )

        if not result_path.exists():

            raise FileNotFoundError(
                "Recommendation results unavailable."
            )

        results = pd.read_csv(result_path)

        recommendations = json.loads(
            results.head(request.limit).to_json(
                orient="records"
            )
        )

        completed_at = datetime.now(timezone.utc)

        execution_time = (
            completed_at - started_at
        ).total_seconds()

        return {
            "status": "success",
            "recommendation_type": "DEMO_ONLY",
            "route": "Pune-Mumbai",
            "vehicle": request.vehicle,
            "current_soc": request.current_soc,
            "target_soc": request.target_soc,
            "assumed_charger_power_kw": (
                request.assumed_charger_power_kw
            ),
            "allow_stale": request.allow_stale,
            "count": len(recommendations),
            "total_eligible_stations": len(results),
            "execution_time_seconds": round(
                execution_time, 3
            ),
            "generated_at": completed_at.isoformat(),
            "best_recommendation": (
                recommendations[0]
                if recommendations else None
            ),
            "recommendations": recommendations,
            "warning": (
                "Research prototype using stored observations "
                "and assumed charging power. "
                "Not intended for live driving decisions."
            )
        }
