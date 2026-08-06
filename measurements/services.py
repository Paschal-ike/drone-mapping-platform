from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError

from accounts.models import User
from audit.models import AuditLogEntry
from audit.services import log_event
from measurements.geometry import line_length_meters, polygon_area_sq_meters
from measurements.models import Measurement
from measurements.permissions import can_delete_measurement, can_save_measurement
from surveys.models import DroneSurvey

_EXPECTED_GEOMETRY_TYPE = {
    Measurement.MeasurementType.POINT: "Point",
    Measurement.MeasurementType.DISTANCE: "LineString",
    Measurement.MeasurementType.AREA: "Polygon",
}


def _validate_geometry(measurement_type: str, geometry: dict) -> None:
    if not isinstance(geometry, dict) or "type" not in geometry or "coordinates" not in geometry:
        raise ValidationError("Invalid geometry: expected a GeoJSON-like object with 'type' and 'coordinates'.")

    expected_type = _EXPECTED_GEOMETRY_TYPE.get(measurement_type)
    if geometry["type"] != expected_type:
        raise ValidationError(f"Geometry type must be '{expected_type}' for a {measurement_type} measurement.")

    coords = geometry["coordinates"]
    if measurement_type == Measurement.MeasurementType.POINT:
        if not (isinstance(coords, list) and len(coords) == 2 and all(isinstance(c, (int, float)) for c in coords)):
            raise ValidationError("Point geometry must be a [lng, lat] pair.")
    elif measurement_type == Measurement.MeasurementType.DISTANCE:
        if not (isinstance(coords, list) and len(coords) >= 2):
            raise ValidationError("LineString geometry must have at least 2 points.")
    elif measurement_type == Measurement.MeasurementType.AREA:
        if not (isinstance(coords, list) and len(coords) >= 1 and len(coords[0]) >= 3):
            raise ValidationError("Polygon geometry must have an exterior ring with at least 3 points.")


def save_measurement(
    *, survey: DroneSurvey, measurement_type: str, label: str, geometry: dict, actor: User
) -> Measurement:
    if not can_save_measurement(actor, survey):
        raise PermissionDenied("You do not have permission to add measurements to this survey.")

    _validate_geometry(measurement_type, geometry)

    value = None
    unit = ""
    if measurement_type == Measurement.MeasurementType.DISTANCE:
        value = Decimal(str(round(line_length_meters(geometry["coordinates"]), 3)))
        unit = "m"
    elif measurement_type == Measurement.MeasurementType.AREA:
        value = Decimal(str(round(polygon_area_sq_meters(geometry["coordinates"][0]), 3)))
        unit = "m²"

    measurement = Measurement.objects.create(
        survey=survey,
        measurement_type=measurement_type,
        label=label,
        geometry=geometry,
        value=value,
        unit=unit,
        created_by=actor,
    )
    log_event(
        actor=actor,
        action=AuditLogEntry.Action.MEASUREMENT_SAVED,
        description=f"Saved a {measurement_type} measurement on survey “{survey.name}”"
        + (f" ({value} {unit})" if value is not None else "")
        + ".",
        target=measurement,
        project=survey.project,
    )
    return measurement


def delete_measurement(*, measurement: Measurement, actor: User) -> None:
    if not can_delete_measurement(actor, measurement):
        raise PermissionDenied("You do not have permission to delete this measurement.")
    measurement.delete()
