
import json
import math

from shapely.geometry import LineString


def create_linestring(points):

    if isinstance(points, str):
        points = json.loads(points)

    if not isinstance(points, list):
        raise ValueError("Coordinates must be a list")

    if len(points) < 2:
        raise ValueError("At least two points required")

    coordinates = []

    for point in points:

        latitude = float(point["latitude"])
        longitude = float(point["longitude"])

        if not (
            math.isfinite(latitude)
            and math.isfinite(longitude)
            and -90 <= latitude <= 90
            and -180 <= longitude <= 180
        ):
            raise ValueError("Invalid coordinates")

        coordinates.append(
            (longitude, latitude)
        )

    geometry = LineString(coordinates)

    if geometry.is_empty or not geometry.is_valid:
        raise ValueError("Invalid LineString geometry")

    return geometry.wkt
