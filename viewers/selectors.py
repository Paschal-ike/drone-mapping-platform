"""
When a survey's orthomosaic came from a real georeferenced upload
(processing.services.do_build_orthomosaic detected a GeoTIFF), its true
WGS84 bounds are already stored on survey.orthomosaic_bounds — use those.

Otherwise the orthomosaic is just the StubEngine's placeholder image, which
has no real geospatial meaning, so we fall back to a fixed default location
purely so the map has something sane to center on.
"""
from decimal import Decimal

from surveys.models import DroneSurvey

PADDING_DEGREES = Decimal("0.0006")
DEFAULT_CENTER_LAT = Decimal("37.421998")
DEFAULT_CENTER_LNG = Decimal("-122.084000")


def get_orthomosaic_bounds(survey: DroneSurvey) -> dict:
    if survey.orthomosaic_bounds:
        return survey.orthomosaic_bounds

    south = DEFAULT_CENTER_LAT - PADDING_DEGREES
    north = DEFAULT_CENTER_LAT + PADDING_DEGREES
    west = DEFAULT_CENTER_LNG - PADDING_DEGREES
    east = DEFAULT_CENTER_LNG + PADDING_DEGREES
    return {"south": float(south), "west": float(west), "north": float(north), "east": float(east)}
