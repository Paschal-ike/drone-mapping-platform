"""
When a survey's orthomosaic came from a real georeferenced upload
(processing.services.do_run_reconstruction detected a GeoTIFF), its true
WGS84 bounds are already stored on survey.orthomosaic_bounds — use those.

Otherwise the orthomosaic is the StubEngine's composited preview collage,
which has no real geospatial bounds, so we derive a reasonable bounding box
from the uploaded images' own EXIF GPS coordinates instead of hand-waving a
fixed rectangle.
"""
from decimal import Decimal

from surveys.models import DroneSurvey

# Roughly 50m of padding in degrees, used when we only have a handful of
# GPS points (or none) and need the map to show more than a pinpoint.
PADDING_DEGREES = Decimal("0.0006")

# Fallback center when no uploaded file has GPS data at all.
DEFAULT_CENTER_LAT = Decimal("37.421998")
DEFAULT_CENTER_LNG = Decimal("-122.084000")


def get_orthomosaic_bounds(survey: DroneSurvey) -> dict:
    if survey.orthomosaic_bounds:
        return survey.orthomosaic_bounds

    coords = list(
        survey.uploaded_files.exclude(latitude=None, longitude=None).values_list("latitude", "longitude")
    )

    if not coords:
        south = DEFAULT_CENTER_LAT - PADDING_DEGREES
        north = DEFAULT_CENTER_LAT + PADDING_DEGREES
        west = DEFAULT_CENTER_LNG - PADDING_DEGREES
        east = DEFAULT_CENTER_LNG + PADDING_DEGREES
    else:
        lats = [lat for lat, _ in coords]
        lngs = [lng for _, lng in coords]
        south, north = min(lats) - PADDING_DEGREES, max(lats) + PADDING_DEGREES
        west, east = min(lngs) - PADDING_DEGREES, max(lngs) + PADDING_DEGREES

    return {"south": float(south), "west": float(west), "north": float(north), "east": float(east)}
