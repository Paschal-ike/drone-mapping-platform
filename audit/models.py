from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from common.models import TimeStampedModel


class AuditLogEntry(TimeStampedModel):
    class Action(models.TextChoices):
        UPLOAD = "upload", "Upload"
        PROCESSING_STARTED = "processing_started", "Processing Started"
        PROCESSING_SUCCEEDED = "processing_succeeded", "Processing Succeeded"
        PROCESSING_FAILED = "processing_failed", "Processing Failed"
        SURVEY_APPROVED = "survey_approved", "Survey Approved"
        SURVEY_REJECTED = "survey_rejected", "Survey Rejected"
        MEASUREMENT_SAVED = "measurement_saved", "Measurement Saved"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_entries"
    )
    action = models.CharField(max_length=32, choices=Action.choices)
    description = models.CharField(max_length=255)
    project = models.ForeignKey(
        "projects.Project", on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_entries"
    )

    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    target = GenericForeignKey("content_type", "object_id")

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "audit log entries"

    def __str__(self) -> str:
        return f"{self.get_action_display()} — {self.description}"
