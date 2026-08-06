from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from django.utils.module_loading import import_string

from accounts.models import User
from audit.models import AuditLogEntry
from audit.services import log_event
from common.geotiff import read_geotiff_bounds, render_geotiff_to_jpeg
from common.storage import resolve_private_path
from processing import exif as exif_utils
from processing.models import ProcessingJob, ProcessingLog
from processing.permissions import can_trigger_processing
from surveys.models import DroneSurvey
from surveys.services import transition_status

Status = ProcessingJob.Status


def log(job: ProcessingJob, step: str, message: str, level: str = ProcessingLog.Level.INFO) -> None:
    ProcessingLog.objects.create(job=job, step=step, level=level, message=message)


def mark_running(job: ProcessingJob, step: str) -> None:
    job.status = Status.RUNNING
    job.current_step = step
    if job.started_at is None:
        job.started_at = timezone.now()
    job.save(update_fields=["status", "current_step", "started_at", "updated_at"])


def mark_step_progress(job: ProcessingJob, percent: int) -> None:
    job.progress_percent = percent
    job.save(update_fields=["progress_percent", "updated_at"])


def mark_failed(job: ProcessingJob, step: str, message: str) -> None:
    job.status = Status.FAILED
    job.error_message = message
    job.finished_at = timezone.now()
    job.save(update_fields=["status", "error_message", "finished_at", "updated_at"])
    log(job, step, message, level=ProcessingLog.Level.ERROR)
    log_event(
        actor=job.triggered_by,
        action=AuditLogEntry.Action.PROCESSING_FAILED,
        description=f"Processing failed for survey “{job.survey.name}” at step '{step}': {message}",
        target=job.survey,
        project=job.survey.project,
    )


def mark_succeeded(job: ProcessingJob) -> None:
    job.status = Status.SUCCEEDED
    job.progress_percent = 100
    job.finished_at = timezone.now()
    job.save(update_fields=["status", "progress_percent", "finished_at", "updated_at"])


def start_processing(*, survey: DroneSurvey, actor: User) -> ProcessingJob:
    if not can_trigger_processing(actor, survey):
        raise PermissionDenied("You do not have permission to process this survey.")

    if survey.status in {DroneSurvey.Status.UPLOADING, DroneSurvey.Status.PROCESSED}:
        transition_status(survey=survey, new_status=DroneSurvey.Status.PROCESSING, actor=actor)
    elif survey.status != DroneSurvey.Status.PROCESSING:
        raise ValidationError(f"Cannot start processing from status '{survey.status}'.")
    # else: survey is already PROCESSING — this is a retry of a failed/stuck job.

    job, _ = ProcessingJob.objects.update_or_create(
        survey=survey,
        defaults={
            "triggered_by": actor,
            "status": Status.PENDING,
            "current_step": "",
            "progress_percent": 0,
            "error_message": "",
            "started_at": None,
            "finished_at": None,
        },
    )

    from processing.tasks import (
        extract_metadata,
        finalize_survey,
        generate_previews,
        run_reconstruction,
        validate_uploaded_files,
    )

    chain_result = (
        validate_uploaded_files.s(job.id)
        | extract_metadata.s()
        | generate_previews.s()
        | run_reconstruction.s()
        | finalize_survey.s()
    ).apply_async()
    job.celery_task_id = chain_result.id
    job.save(update_fields=["celery_task_id", "updated_at"])

    log_event(
        actor=actor,
        action=AuditLogEntry.Action.PROCESSING_STARTED,
        description=f"Started processing for survey “{survey.name}”.",
        target=survey,
        project=survey.project,
    )
    return job


def do_validate_uploaded_files(job: ProcessingJob) -> None:
    survey = job.survey
    mark_running(job, "validate")
    count = survey.uploaded_files.count()
    if count == 0:
        raise ValidationError("No files have been uploaded for this survey.")
    log(job, "validate", f"Found {count} uploaded file(s).")
    mark_step_progress(job, 15)


def do_extract_metadata(job: ProcessingJob) -> None:
    survey = job.survey
    mark_running(job, "metadata")
    with_gps = 0
    for uploaded in survey.uploaded_files.all():
        absolute_path = resolve_private_path(uploaded.stored_path)
        metadata = exif_utils.extract_metadata(absolute_path)
        uploaded.latitude = metadata.latitude
        uploaded.longitude = metadata.longitude
        uploaded.altitude_meters = metadata.altitude_meters
        uploaded.captured_at = metadata.captured_at
        uploaded.save(update_fields=["latitude", "longitude", "altitude_meters", "captured_at", "updated_at"])
        if metadata.latitude is not None:
            with_gps += 1
    log(job, "metadata", f"Extracted EXIF metadata from {survey.uploaded_files.count()} file(s), {with_gps} with GPS data.")
    mark_step_progress(job, 40)


def do_generate_previews(job: ProcessingJob) -> None:
    from PIL import Image

    survey = job.survey
    mark_running(job, "previews")
    generated = 0
    for uploaded in survey.uploaded_files.all():
        source_path = resolve_private_path(uploaded.stored_path)
        preview_relative = f"surveys/{survey.id}/previews/{uploaded.id}.jpg"
        preview_absolute = resolve_private_path(preview_relative)
        preview_absolute.parent.mkdir(parents=True, exist_ok=True)
        try:
            with Image.open(source_path) as img:
                img = img.convert("RGB")
                img.thumbnail((400, 400))
                img.save(preview_absolute, "JPEG", quality=85)
        except Exception as exc:  # noqa: BLE001 — raw formats Pillow can't decode are skipped, not fatal
            log(job, "previews", f"Could not generate preview for {uploaded.original_filename}: {exc}", level=ProcessingLog.Level.WARNING)
            continue
        uploaded.preview_path = preview_relative
        uploaded.save(update_fields=["preview_path", "updated_at"])
        generated += 1
    log(job, "previews", f"Generated {generated} preview thumbnail(s).")
    mark_step_progress(job, 65)


def do_run_reconstruction(job: ProcessingJob) -> None:
    survey = job.survey
    mark_running(job, "reconstruction")

    engine_cls = import_string(settings.PROCESSING_ENGINE)
    engine = engine_cls()

    orthomosaic_relative = f"surveys/{survey.id}/orthomosaic.jpg"
    model_relative = f"surveys/{survey.id}/model.glb"
    orthomosaic_absolute = resolve_private_path(orthomosaic_relative)
    model_absolute = resolve_private_path(model_relative)
    orthomosaic_absolute.parent.mkdir(parents=True, exist_ok=True)

    geotiff_upload = survey.uploaded_files.filter(is_orthomosaic=True).first()
    bounds = None
    if geotiff_upload is not None:
        geotiff_absolute = resolve_private_path(geotiff_upload.stored_path)
        bounds = read_geotiff_bounds(geotiff_absolute)

    if geotiff_upload is not None and bounds is not None:
        render_geotiff_to_jpeg(geotiff_absolute, orthomosaic_absolute)
        log(
            job,
            "reconstruction",
            f"Using georeferenced orthomosaic “{geotiff_upload.original_filename}” (real bounds).",
        )
    else:
        preview_paths = [
            resolve_private_path(f.preview_path)
            for f in survey.uploaded_files.exclude(preview_path="")
        ]
        engine.generate_orthomosaic(survey, preview_paths, orthomosaic_absolute)
        log(job, "reconstruction", f"No georeferenced orthomosaic found; generated stub composite using {engine_cls.__name__}.")

    engine.generate_mesh(survey, model_absolute)

    survey.orthomosaic_path = orthomosaic_relative
    survey.model_glb_path = model_relative
    survey.orthomosaic_bounds = bounds.as_dict() if bounds is not None else None
    survey.save(update_fields=["orthomosaic_path", "model_glb_path", "orthomosaic_bounds", "updated_at"])

    mark_step_progress(job, 90)


def do_finalize(job: ProcessingJob) -> None:
    survey = job.survey
    mark_running(job, "finalize")
    actor = job.triggered_by or survey.created_by
    transition_status(survey=survey, new_status=DroneSurvey.Status.PROCESSED, actor=actor)
    log(job, "finalize", "Survey marked as processed.")
    mark_succeeded(job)
    log_event(
        actor=actor,
        action=AuditLogEntry.Action.PROCESSING_SUCCEEDED,
        description=f"Processing succeeded for survey “{survey.name}”.",
        target=survey,
        project=survey.project,
    )
