from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class UploadedFile(TimeStampedModel):
    survey = models.ForeignKey(
        "surveys.DroneSurvey", on_delete=models.CASCADE, related_name="uploaded_files"
    )
    original_filename = models.CharField(max_length=255)
    stored_path = models.CharField(max_length=500, help_text="Path relative to PRIVATE_MEDIA_ROOT")
    size_bytes = models.BigIntegerField()
    sha256 = models.CharField(max_length=64, db_index=True)
    content_type = models.CharField(max_length=100, blank=True)
    is_duplicate = models.BooleanField(default=False)
    duplicate_of = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="duplicates"
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="uploaded_files"
    )

    # Detected at ingest time (common.geotiff) — a .tif/.tiff carrying real
    # GeoTIFF georeferencing tags, as opposed to a raw camera photo. When
    # present, the processing pipeline uses it directly as the orthomosaic
    # instead of compositing a stub from preview thumbnails.
    is_orthomosaic = models.BooleanField(default=False)

    # Populated by processing.services.do_extract_metadata / do_generate_previews.
    preview_path = models.CharField(max_length=500, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    altitude_meters = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    captured_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["original_filename"]

    def __str__(self) -> str:
        return self.original_filename
