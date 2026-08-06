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

    site = models.ForeignKey("projects.Site", on_delete=models.CASCADE, related_name="surveys")
    name = models.CharField(max_length=255)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    flown_at = models.DateField("Date flown", null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="surveys_created"
    )

    # Populated by processing.services.do_run_reconstruction — paths relative to PRIVATE_MEDIA_ROOT.
    orthomosaic_path = models.CharField(max_length=500, blank=True)
    model_glb_path = models.CharField(max_length=500, blank=True)
    # Real WGS84 bounds ({south, west, north, east}) when orthomosaic_path came
    # from a georeferenced upload; null when it's the stub-composited preview
    # collage, in which case viewers.selectors falls back to EXIF-derived bounds.
    orthomosaic_bounds = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "drone survey"
        verbose_name_plural = "drone surveys"

    @property
    def project(self):
        return self.site.project

    def __str__(self) -> str:
        return self.name
