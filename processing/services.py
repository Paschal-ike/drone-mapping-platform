import shutil
from pathlib import Path

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from django.utils.module_loading import import_string

from accounts.models import User
from audit.models import AuditLogEntry
from audit.services import log_event
from common.geotiff import read_geotiff_bounds, render_geotiff_to_png
from common.glb import recenter_model_positions
from common.storage import resolve_private_path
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

    existing_job = getattr(survey, "processing_job", None)
    is_retry = existing_job is not None and existing_job.status == Status.FAILED

    if is_retry and existing_job.retry_count >= settings.MAX_PROCESSING_RETRIES:
        raise ValidationError(
            f"This job has already failed {existing_job.retry_count} time(s), reaching the retry limit "
            f"({settings.MAX_PROCESSING_RETRIES}). Investigate the error before trying again — "
            "raise MAX_PROCESSING_RETRIES to override, or re-upload to start a fresh job."
        )

    if survey.status in {DroneSurvey.Status.UPLOADING, DroneSurvey.Status.PROCESSED}:
        transition_status(survey=survey, new_status=DroneSurvey.Status.PROCESSING, actor=actor)
    elif survey.status != DroneSurvey.Status.PROCESSING:
        raise ValidationError(f"Cannot start processing from status '{survey.status}'.")
    # else: survey is already PROCESSING — this is a retry of a failed/stuck job.

    next_retry_count = existing_job.retry_count + 1 if is_retry else 0

    job, _ = ProcessingJob.objects.update_or_create(
        survey=survey,
        defaults={
            "triggered_by": actor,
            "status": Status.PENDING,
            "current_step": "",
            "progress_percent": 0,
            "retry_count": next_retry_count,
            "error_message": "",
            "started_at": None,
            "finished_at": None,
        },
    )

    from processing.tasks import build_model, build_orthomosaic, finalize_survey, validate_uploaded_files

    chain_result = (
        validate_uploaded_files.s(job.id) | build_orthomosaic.s() | build_model.s() | finalize_survey.s()
    ).apply_async()
    job.celery_task_id = chain_result.id
    job.save(update_fields=["celery_task_id", "updated_at"])

    if is_retry:
        log_event(
            actor=actor,
            action=AuditLogEntry.Action.PROCESSING_RETRIED,
            description=f"Retried processing for survey “{survey.name}” (attempt {next_retry_count}/{settings.MAX_PROCESSING_RETRIES}).",
            target=survey,
            project=survey.project,
        )
    else:
        log_event(
            actor=actor,
            action=AuditLogEntry.Action.PROCESSING_STARTED,
            description=f"Started processing for survey “{survey.name}”.",
            target=survey,
            project=survey.project,
        )
    return job


def clear_failed_job(*, survey: DroneSurvey, actor: User) -> None:
    if not can_trigger_processing(actor, survey):
        raise PermissionDenied("You do not have permission to modify this survey's processing.")

    job = getattr(survey, "processing_job", None)
    if job is None or job.status != Status.FAILED:
        raise ValidationError("There is no failed processing job to clear.")

    job.delete()
    transition_status(survey=survey, new_status=DroneSurvey.Status.UPLOADING, actor=actor)
    log_event(
        actor=actor,
        action=AuditLogEntry.Action.PROCESSING_CLEARED,
        description=f"Cleared the failed processing job for survey “{survey.name}”.",
        target=survey,
        project=survey.project,
    )


def do_validate_uploaded_files(job: ProcessingJob) -> None:
    survey = job.survey
    mark_running(job, "validate")
    count = survey.uploaded_files.count()
    if count == 0:
        raise ValidationError("No files have been uploaded for this survey.")
    log(job, "validate", f"Found {count} uploaded file(s).")
    mark_step_progress(job, 20)


def do_build_orthomosaic(job: ProcessingJob) -> None:
    from PIL import Image

    survey = job.survey
    mark_running(job, "orthomosaic")

    geotiff_upload = survey.uploaded_files.filter(is_orthomosaic=True).order_by("-created_at").first()
    bounds = None
    if geotiff_upload is not None:
        geotiff_absolute = resolve_private_path(geotiff_upload.stored_path)
        bounds = read_geotiff_bounds(geotiff_absolute)

    if geotiff_upload is not None and bounds is not None:
        # .png, not .jpg: render_geotiff_to_png makes nodata borders
        # transparent, which JPEG can't represent.
        orthomosaic_relative = f"surveys/{survey.id}/orthomosaic.png"
        orthomosaic_absolute = resolve_private_path(orthomosaic_relative)
        orthomosaic_absolute.parent.mkdir(parents=True, exist_ok=True)

        render_geotiff_to_png(geotiff_absolute, orthomosaic_absolute)

        preview_relative = f"surveys/{survey.id}/previews/{geotiff_upload.id}.jpg"
        preview_absolute = resolve_private_path(preview_relative)
        preview_absolute.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(orthomosaic_absolute) as img:
            thumb = img.convert("RGB")  # drop alpha -- JPEG has no alpha channel
            thumb.thumbnail((400, 400))
            thumb.save(preview_absolute, "JPEG", quality=85)
        geotiff_upload.preview_path = preview_relative
        geotiff_upload.save(update_fields=["preview_path", "updated_at"])

        log(job, "orthomosaic", f"Using georeferenced orthomosaic “{geotiff_upload.original_filename}” (real bounds).")
    else:
        orthomosaic_relative = f"surveys/{survey.id}/orthomosaic.jpg"
        orthomosaic_absolute = resolve_private_path(orthomosaic_relative)
        orthomosaic_absolute.parent.mkdir(parents=True, exist_ok=True)

        engine_cls = import_string(settings.PROCESSING_ENGINE)
        engine_cls().generate_orthomosaic(survey, orthomosaic_absolute)
        log(job, "orthomosaic", "No georeferenced orthomosaic uploaded; using placeholder.")

    survey.orthomosaic_path = orthomosaic_relative
    survey.orthomosaic_bounds = bounds.as_dict() if bounds is not None else None
    survey.coordinate_reference_system = f"EPSG:{bounds.source_epsg}" if bounds is not None else ""
    survey.save(update_fields=["orthomosaic_path", "orthomosaic_bounds", "coordinate_reference_system", "updated_at"])

    mark_step_progress(job, 55)


def do_build_model(job: ProcessingJob) -> None:
    survey = job.survey
    mark_running(job, "model")

    model_upload = survey.uploaded_files.filter(is_model=True).order_by("-created_at").first()
    if model_upload is not None:
        # Preserve the uploaded format (.glb binary or .gltf-style .json) rather
        # than always naming the stored file .glb -- GLTFLoader on the frontend
        # auto-detects either from content, but the extension should still be honest.
        model_ext = Path(model_upload.stored_path).suffix or ".glb"
        model_relative = f"surveys/{survey.id}/model{model_ext}"
        model_absolute = resolve_private_path(model_relative)
        model_absolute.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(resolve_private_path(model_upload.stored_path), model_absolute)
        log(job, "model", f"Using uploaded 3D model “{model_upload.original_filename}”.")
    else:
        model_relative = f"surveys/{survey.id}/model.glb"
        model_absolute = resolve_private_path(model_relative)
        model_absolute.parent.mkdir(parents=True, exist_ok=True)
        engine_cls = import_string(settings.PROCESSING_ENGINE)
        engine_cls().generate_mesh(survey, model_absolute)
        log(job, "model", "No 3D model uploaded; using placeholder.")

    try:
        if recenter_model_positions(model_absolute):
            log(job, "model", "Re-centered model geometry to the origin for viewer precision.")
    except Exception as exc:
        # A model this can't parse (unusual glTF structure, etc.) still
        # serves fine as-is -- centering is a viewer-quality improvement,
        # not something worth failing the whole processing job over.
        log(job, "model", f"Could not re-center model geometry: {exc}", level=ProcessingLog.Level.WARNING)

    survey.model_glb_path = model_relative
    survey.save(update_fields=["model_glb_path", "updated_at"])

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
