
from fastapi import APIRouter, HTTPException
from database.connection import get_connection

router = APIRouter(
    prefix="/api/elevation",
    tags=["Route Elevation"]
)


@router.get("/")
def get_elevation(route_id: int | None = None):

    connection = get_connection()
    cursor = connection.cursor()

    try:
        if route_id is None:
            cursor.execute("""
                SELECT route_id
                FROM route_elevation
                ORDER BY collected_at DESC
                LIMIT 1
            """)

            result = cursor.fetchone()

            if not result:
                raise HTTPException(
                    status_code=404,
                    detail="No elevation data found"
                )

            route_id = result[0]

        cursor.execute("""
            SELECT
                point_number,
                distance_along_route_km,
                elevation_m,
                gradient_percent,
                terrain_type
            FROM route_elevation
            WHERE route_id = %s
              AND collected_at = (
                  SELECT MAX(collected_at)
                  FROM route_elevation
                  WHERE route_id = %s
              )
            ORDER BY point_number
        """, (route_id, route_id))

        rows = cursor.fetchall()

        if not rows:
            raise HTTPException(
                status_code=404,
                detail="Elevation data not found for this route"
            )

        points = [
            {
                "point_number": row[0],
                "distance_km": float(row[1]),
                "elevation_m": float(row[2]),
                "gradient_percent": (
                    float(row[3])
                    if row[3] is not None else None
                ),
                "terrain_type": row[4]
            }
            for row in rows
        ]

        elevations = [
            point["elevation_m"]
            for point in points
        ]

        return {
            "route_id": route_id,
            "count": len(points),
            "min_elevation_m": min(elevations),
            "max_elevation_m": max(elevations),
            "average_elevation_m": round(
                sum(elevations) / len(elevations), 2
            ),
            "points": points
        }

    finally:
        cursor.close()
        connection.close()
