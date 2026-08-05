"""
Server-authoritative geometry math for measurements — values are always
computed here from the saved geometry, never trusted from the client.

Good enough for construction-site scale (up to a few km): haversine for
distance, and an equirectangular projection (flat-earth approximation
scaled by cos(latitude)) for polygon area via the shoelace formula. Neither
is geodetically exact over large areas, but at this scale the error is
negligible and the alternative (a full geodesic library) is overkill for
an MVP.
"""
import math

EARTH_RADIUS_METERS = 6_371_000.0


def haversine_meters(lng1: float, lat1: float, lng2: float, lat2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_METERS * math.asin(math.sqrt(a))


def line_length_meters(coordinates: list[list[float]]) -> float:
    total = 0.0
    for (lng1, lat1), (lng2, lat2) in zip(coordinates, coordinates[1:]):
        total += haversine_meters(lng1, lat1, lng2, lat2)
    return total


def polygon_area_sq_meters(coordinates: list[list[float]]) -> float:
    ring = coordinates[:-1] if coordinates and coordinates[0] == coordinates[-1] else coordinates
    if len(ring) < 3:
        return 0.0

    mean_lat = sum(lat for _, lat in ring) / len(ring)
    meters_per_deg_lat = 111_320.0
    meters_per_deg_lng = 111_320.0 * math.cos(math.radians(mean_lat))

    projected = [(lng * meters_per_deg_lng, lat * meters_per_deg_lat) for lng, lat in ring]

    area = 0.0
    for (x1, y1), (x2, y2) in zip(projected, projected[1:] + projected[:1]):
        area += x1 * y2 - x2 * y1
    return abs(area) / 2
