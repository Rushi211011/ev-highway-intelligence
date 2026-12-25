
from fastapi import APIRouter, HTTPException, Query

from database.connection import get_connection


router = APIRouter(
    prefix="/api/stations",
    tags=["Charging Stations"]
)


@router.get("/")
def get_stations(
    limit: int = Query(default=100, ge=1, le=500)
):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                station_id,
                station_name,
                latitude,
                longitude
            FROM public.charging_stations
            ORDER BY station_id
            LIMIT %s
        """, (limit,))

        columns = [
            column[0]
            for column in cursor.description
        ]

        stations = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

        cursor.close()

        return {
            "count": len(stations),
            "stations": stations
        }

    finally:
        connection.close()


@router.get("/{station_id}/availability")
def get_station_availability(station_id: int):

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            SELECT DISTINCT ON (connector_type)
                station_id,
                connector_type,
                total_connectors,
                available,
                occupied,
                reserved,
                unknown,
                out_of_service,
                charger_status,
                collected_at,
                ROUND(
                    EXTRACT(
                        EPOCH FROM (NOW() - collected_at)
                    ) / 60,
                    2
                ) AS observation_age_minutes

            FROM public.charger_availability

            WHERE station_id = %s

            ORDER BY
                connector_type,
                collected_at DESC
        """, (station_id,))

        columns = [
            column[0]
            for column in cursor.description
        ]

        observations = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

        cursor.close()

        if not observations:

            raise HTTPException(
                status_code=404,
                detail="No availability observations found."
            )

        for observation in observations:

            age = observation["observation_age_minutes"]

            observation["data_freshness"] = (
                "RECENT"
                if 0 <= age <= 15
                else "STALE_OR_INVALID"
            )

        return {
            "station_id": station_id,
            "data_type": "Stored availability snapshots",
            "observations": observations
        }

    finally:
        connection.close()
