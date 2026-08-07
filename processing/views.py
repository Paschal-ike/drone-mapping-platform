import mimetypes
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from common.ratelimit import rate_limit
from common.storage import stream_private_file
from processing import services
from processing.permissions import can_view_processing
from surveys.models import DroneSurvey


@login_required
@require_POST
@rate_limit("processing_retry", limit=settings.RATE_LIMIT_PROCESSING_RETRY_PER_MIN)
def start_processing_view(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    try:
        services.start_processing(survey=survey, actor=request.user)
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    else:
        messages.success(request, "Processing started.")
    return redirect("surveys:survey_detail", pk=survey.pk)


@login_required
@require_POST
def clear_failed_job_view(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    try:
        services.clear_failed_job(survey=survey, actor=request.user)
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    else:
        messages.success(request, "Cleared the failed processing job.")
    return redirect("surveys:survey_detail", pk=survey.pk)


@login_required
def processing_status(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    if not can_view_processing(request.user, survey):
        raise PermissionDenied

    job = getattr(survey, "processing_job", None)
    if job is None:
        return JsonResponse({"status": "not_started", "current_step": "", "progress_percent": 0, "error_message": "", "logs": []})

    logs = [
        {"step": entry.step, "level": entry.level, "message": entry.message, "created_at": entry.created_at.isoformat()}
        for entry in job.logs.order_by("-created_at")[:20]
    ]
    return JsonResponse(
        {
            "status": job.status,
            "current_step": job.current_step,
            "progress_percent": job.progress_percent,
            "error_message": job.error_message,
            "logs": list(reversed(logs)),
        }
    )


@login_required
def download_orthomosaic(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    if not can_view_processing(request.user, survey):
        raise PermissionDenied
    if not survey.orthomosaic_path:
        raise PermissionDenied
    ext = Path(survey.orthomosaic_path).suffix
    content_type = mimetypes.guess_type(survey.orthomosaic_path)[0] or "application/octet-stream"
    return stream_private_file(
        survey.orthomosaic_path,
        download_name=f"{survey.name}-orthomosaic{ext}",
        content_type=content_type,
        disposition="inline",
    )


_MODEL_CONTENT_TYPES = {
    ".glb": "model/gltf-binary",
    ".json": "model/gltf+json",
}


@login_required
def download_model(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    if not can_view_processing(request.user, survey):
        raise PermissionDenied
    if not survey.model_glb_path:
        raise PermissionDenied
    ext = Path(survey.model_glb_path).suffix or ".glb"
    content_type = _MODEL_CONTENT_TYPES.get(ext, "application/octet-stream")
    return stream_private_file(survey.model_glb_path, download_name=f"{survey.name}-model{ext}", content_type=content_type)
