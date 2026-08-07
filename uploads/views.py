from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from audit.models import AuditLogEntry
from audit.services import log_event
from common.ratelimit import rate_limit
from common.storage import stream_private_file
from surveys.models import DroneSurvey
from surveys.permissions import can_view_survey
from uploads import selectors, services
from uploads.models import ArchiveImportJob, UploadedFile
from uploads.permissions import can_download_file, can_upload_to_survey


@login_required
def upload_page(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    if not can_view_survey(request.user, survey):
        raise PermissionDenied
    context = {
        "survey": survey,
        "files": selectors.files_for_survey(survey),
        "can_upload": can_upload_to_survey(request.user, survey),
    }
    return render(request, "uploads/upload.html", context)


@login_required
@require_POST
@rate_limit("upload", limit=settings.RATE_LIMIT_UPLOAD_PER_MIN)
def upload_file(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    if not can_upload_to_survey(request.user, survey):
        raise PermissionDenied

    uploaded = request.FILES.get("file")
    if not uploaded:
        return JsonResponse({"error": "No file provided."}, status=400)

    try:
        record = services.ingest_file(survey=survey, uploaded_file=uploaded, uploaded_by=request.user)
    except ValidationError as exc:
        return JsonResponse({"error": "; ".join(exc.messages)}, status=400)

    return JsonResponse(
        {
            "id": record.id,
            "filename": record.original_filename,
            "size_bytes": record.size_bytes,
            "sha256": record.sha256,
            "is_duplicate": record.is_duplicate,
            "download_url": reverse("uploads:download_file", args=[record.id]),
        },
        status=201,
    )


@login_required
@require_POST
@rate_limit("archive_upload", limit=settings.RATE_LIMIT_ARCHIVE_UPLOAD_PER_MIN)
def upload_archive(request, survey_id):
    survey = get_object_or_404(DroneSurvey, pk=survey_id)
    if not can_upload_to_survey(request.user, survey):
        raise PermissionDenied

    uploaded = request.FILES.get("file")
    if not uploaded:
        return JsonResponse({"error": "No file provided."}, status=400)

    try:
        job = services.start_archive_import(survey=survey, uploaded_file=uploaded, uploaded_by=request.user)
    except ValidationError as exc:
        return JsonResponse({"error": "; ".join(exc.messages)}, status=400)

    from uploads.tasks import import_archive

    import_archive.delay(job.id)

    return JsonResponse(
        {"job_id": job.id, "status_url": reverse("uploads:archive_import_status", args=[job.id])},
        status=202,
    )


@login_required
def archive_import_status(request, job_id):
    job = get_object_or_404(ArchiveImportJob.objects.select_related("survey"), pk=job_id)
    if not can_view_survey(request.user, job.survey):
        raise PermissionDenied
    return JsonResponse(
        {
            "status": job.status,
            "files_scanned": job.files_scanned,
            "files_kept": job.files_kept,
            "files_skipped": job.files_skipped,
            "tile_pyramid_found": job.tile_pyramid_found,
            "error_message": job.error_message,
        }
    )


@login_required
def download_file(request, pk):
    uploaded = get_object_or_404(UploadedFile, pk=pk)
    if not can_download_file(request.user, uploaded):
        raise PermissionDenied
    log_event(
        actor=request.user,
        action=AuditLogEntry.Action.FILE_DOWNLOADED,
        description=f"Downloaded “{uploaded.original_filename}” from survey “{uploaded.survey.name}”.",
        target=uploaded,
        project=uploaded.survey.project,
    )
    return stream_private_file(
        uploaded.stored_path,
        download_name=uploaded.original_filename,
        content_type=uploaded.content_type or "application/octet-stream",
    )


@login_required
def preview_file(request, pk):
    uploaded = get_object_or_404(UploadedFile, pk=pk)
    if not can_download_file(request.user, uploaded):
        raise PermissionDenied
    if not uploaded.preview_path:
        raise PermissionDenied
    return stream_private_file(
        uploaded.preview_path,
        download_name=f"preview-{uploaded.original_filename}",
        content_type="image/jpeg",
        disposition="inline",
    )
