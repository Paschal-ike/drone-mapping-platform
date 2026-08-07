from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class DroneSurvey(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        UPLOADING = "uploading", "Uploading"
        PROCESSING = "processing", "Processing"
        PROCESSED = "processed", "Processed"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        ARCHIVED = "archived", "Archived"

    site = models.ForeignKey("projects.Site", on_delete=models.CASCADE, related_name="surveys")
    name = models.CharField(max_length=255)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    flown_at = models.DateField("Date flown", null=True, blank=True)

    # Free-text rather than a User FK — the person flying the drone in the
    # field is frequently not a registered platform user.
    drone_model = models.CharField(max_length=100, blank=True)
    pilot = models.CharField(max_length=150, blank=True)
    # Populated automatically from the uploaded orthomosaic's own GeoTIFF tags
    # (see processing.services.do_build_orthomosaic) — the *source* CRS
    # before we reproject to WGS84 for the Leaflet viewer, e.g. "EPSG:32610".
    coordinate_reference_system = models.CharField(max_length=32, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="surveys_created"
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="surveys_approved"
    )

    # Populated by processing.services.do_build_orthomosaic / do_build_model — paths relative to PRIVATE_MEDIA_ROOT.
    orthomosaic_path = models.CharField(max_length=500, blank=True)
    model_glb_path = models.CharField(max_length=500, blank=True)
    # Real WGS84 bounds ({south, west, north, east}) when orthomosaic_path came
    # from a georeferenced upload; null when it's the stub placeholder, in
    # which case viewers.selectors falls back to a fixed default location.
    orthomosaic_bounds = models.JSONField(null=True, blank=True)

    # A pre-rendered Web Mercator XYZ tile pyramid harvested from an uploaded
    # archive (see uploads.archive) -- some photogrammetry tools (e.g. DJI
    # Terra) already produce one as {tile_path}/{z}/{x}/{y}.png. When present,
    # the 2D viewer uses it via L.tileLayer instead of the single flat
    # orthomosaic_path image, since real tiles stay sharp at any zoom level
    # rather than being one downsampled image the browser has to stretch.
    tile_path = models.CharField(max_length=500, blank=True)
    tile_min_zoom = models.PositiveSmallIntegerField(null=True, blank=True)
    tile_max_zoom = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "drone survey"
        verbose_name_plural = "drone surveys"

    @property
    def project(self):
        return self.site.project

    def __str__(self) -> str:
        return self.name
