from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class Measurement(TimeStampedModel):
    class MeasurementType(models.TextChoices):
        DISTANCE = "distance", "Distance"
        AREA = "area", "Area"
        POINT = "point", "Point"

    survey = models.ForeignKey(
        "surveys.DroneSurvey", on_delete=models.CASCADE, related_name="measurements"
    )
    measurement_type = models.CharField(max_length=16, choices=MeasurementType.choices)
    label = models.CharField(max_length=255, blank=True)
    # GeoJSON-style geometry: {"type": "Point"|"LineString"|"Polygon", "coordinates": [...]}
    # Coordinates are [lng, lat] pairs, matching GeoJSON order (not [lat, lng]).
    geometry = models.JSONField()
    value = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    unit = models.CharField(max_length=16, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="measurements_created"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.label or f"{self.get_measurement_type_display()} on {self.survey_id}"
