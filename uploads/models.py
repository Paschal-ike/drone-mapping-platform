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

    # Detected/validated at ingest time — is_orthomosaic requires real GeoTIFF
    # georeferencing tags (common.geotiff), is_model requires a structurally
    # valid GLB (common.glb). Every stored UploadedFile is exactly one of
    # these; anything else is rejected at upload (see uploads/services.py).
    is_orthomosaic = models.BooleanField(default=False)
    is_model = models.BooleanField(default=False)

    # A small thumbnail of the orthomosaic, populated alongside the full-size
    # render in processing.services.do_build_orthomosaic — used for the
    # dashboard's preview strip. Never set for 3D models.
    preview_path = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["original_filename"]

    def __str__(self) -> str:
        return self.original_filename
