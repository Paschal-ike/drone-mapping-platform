from measurements.models import Measurement


def serialize_measurement(measurement: Measurement) -> dict:
    return {
        "id": measurement.id,
        "measurement_type": measurement.measurement_type,
        "label": measurement.label,
        "geometry": measurement.geometry,
        "value": str(measurement.value) if measurement.value is not None else None,
        "unit": measurement.unit,
        "created_by": str(measurement.created_by),
        "created_at": measurement.created_at.isoformat(),
    }
