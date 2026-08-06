import hashlib
import uuid
from pathlib import Path

from django.core.exceptions import PermissionDenied, ValidationError

from accounts.models import User
from audit.models import AuditLogEntry
from audit.services import log_event
from common.storage import resolve_private_path
from surveys.models import DroneSurvey
from surveys.services import transition_status
from uploads.models import UploadedFile
from uploads.permissions import can_upload_to_survey
from uploads.validators import classify_and_verify, validate_upload_metadata


def ingest_file(*, survey: DroneSurvey, uploaded_file, uploaded_by: User) -> UploadedFile:
    if not can_upload_to_survey(uploaded_by, survey):
        raise PermissionDenied("You do not have permission to upload files to this survey.")

    original_name = Path(uploaded_file.name).name

    try:
        validate_upload_metadata(uploaded_file)

        ext = Path(uploaded_file.name).suffix.lower()
        relative_path = f"surveys/{survey.id}/{uuid.uuid4().hex}{ext}"
        absolute_path = resolve_private_path(relative_path)
        absolute_path.parent.mkdir(parents=True, exist_ok=True)

        hasher = hashlib.sha256()
        size = 0
        try:
            with open(absolute_path, "wb") as dest:
                for chunk in uploaded_file.chunks():
                    hasher.update(chunk)
                    dest.write(chunk)
                    size += len(chunk)

            kind = classify_and_verify(absolute_path)
        except ValidationError:
            absolute_path.unlink(missing_ok=True)
            raise
    except ValidationError as exc:
        log_event(
            actor=uploaded_by,
            action=AuditLogEntry.Action.UPLOAD_FAILED,
            description=f"Upload of “{original_name}” to survey “{survey.name}” failed: {'; '.join(exc.messages)}",
            target=survey,
            project=survey.project,
        )
        raise

    sha256_hex = hasher.hexdigest()
    duplicate_of = (
        UploadedFile.objects.filter(survey__site__project=survey.project, sha256=sha256_hex)
        .order_by("created_at")
        .first()
    )

    record = UploadedFile.objects.create(
        survey=survey,
        original_filename=Path(uploaded_file.name).name,
        stored_path=relative_path,
        size_bytes=size,
        sha256=sha256_hex,
        content_type=uploaded_file.content_type or "",
        is_duplicate=duplicate_of is not None,
        duplicate_of=duplicate_of,
        is_orthomosaic=kind == "orthomosaic",
        is_model=kind == "model",
        uploaded_by=uploaded_by,
    )

    if survey.status in {DroneSurvey.Status.DRAFT, DroneSurvey.Status.REJECTED}:
        transition_status(survey=survey, new_status=DroneSurvey.Status.UPLOADING, actor=uploaded_by)

    log_event(
        actor=uploaded_by,
        action=AuditLogEntry.Action.UPLOAD,
        description=f"Uploaded “{record.original_filename}” ({kind}) to survey “{survey.name}”"
        + (" (duplicate)" if record.is_duplicate else ""),
        target=record,
        project=survey.project,
    )

    return record
