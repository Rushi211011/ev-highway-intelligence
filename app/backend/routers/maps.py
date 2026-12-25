
import json

from fastapi import APIRouter, HTTPException

from database.connection import get_connection


router = APIRouter(
    prefix="/api/maps",
    tags=["Geographic Maps"]
)


@router.get("/route")
def get_route(route_id: int | None = None):

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            SELECT
                route_id,
                ST_AsGeoJSON(geometry) AS geojson
            FROM routes
            WHERE geometry IS NOT NULL
              AND (%s IS NULL OR route_id = %s)
            ORDER BY route_id DESC
            LIMIT 1
        """, (route_id, route_id))

        row = cursor.fetchone()

        if not row:
            raise HTTPException(
                status_code=404,
                detail="Route geometry not found."
            )

        if isinstance(row, dict):
            selected_route_id = row["route_id"]
            geojson = row["geojson"]
        else:
            selected_route_id = row[0]
            geojson = row[1]

        return {
            "route_id": selected_route_id,
            "geometry": json.loads(geojson)
        }

    finally:
        cursor.close()
        connection.close()


@router.get("/stations")
def get_map_stations():

    connection = get_connection()
    cursor = connection.cursor()

    try:

        cursor.execute("""
            SELECT
                station_id,
                station_name,
                latitude,
                longitude
            FROM charging_stations
            WHERE geometry IS NOT NULL
            ORDER BY station_id
        """)

        rows = cursor.fetchall()

        stations = [
            dict(row) if isinstance(row, dict)
            else {
                "station_id": row[0],
                "station_name": row[1],
                "latitude": row[2],
                "longitude": row[3]
            }
            for row in rows
        ]

        return {
            "count": len(stations),
            "stations": stations
        }

    finally:
        cursor.close()
        connection.close()
