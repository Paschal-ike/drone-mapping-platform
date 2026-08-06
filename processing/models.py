from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class ProcessingJob(TimeStampedModel):
    """
    One active job per survey — re-triggering processing resets and reruns
    this same row rather than creating a new one, since every pipeline step
    writes to deterministic file paths and is safe to redo.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    survey = models.OneToOneField(
        "surveys.DroneSurvey", on_delete=models.CASCADE, related_name="processing_job"
    )
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    current_step = models.CharField(max_length=32, blank=True)
    progress_percent = models.PositiveSmallIntegerField(default=0)
    # Incremented each time processing is re-triggered after a FAILED run
    # (not on a fresh first run) — see processing.services.start_processing
    # and settings.MAX_PROCESSING_RETRIES for the cap on further attempts.
    retry_count = models.PositiveSmallIntegerField(default=0)
    celery_task_id = models.CharField(max_length=155, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    def __str__(self) -> str:
        return f"ProcessingJob(survey={self.survey_id}, status={self.status})"


class ProcessingLog(TimeStampedModel):
    class Level(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        ERROR = "error", "Error"

    job = models.ForeignKey(ProcessingJob, on_delete=models.CASCADE, related_name="logs")
    step = models.CharField(max_length=32)
    level = models.CharField(max_length=16, choices=Level.choices, default=Level.INFO)
    message = models.TextField()

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"[{self.step}] {self.message[:50]}"
