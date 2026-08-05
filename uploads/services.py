import hashlib
import uuid
from pathlib import Path

from django.core.exceptions import PermissionDenied, ValidationError

from accounts.models import User
from common.storage import resolve_private_path
from surveys.models import DroneSurvey
from surveys.services import transition_status
from uploads.models import UploadedFile
from uploads.permissions import can_upload_to_survey
from uploads.validators import validate_upload_metadata, verify_image_integrity


def ingest_file(*, survey: DroneSurvey, uploaded_file, uploaded_by: User) -> UploadedFile:
    if not can_upload_to_survey(uploaded_by, survey):
        raise PermissionDenied("You do not have permission to upload files to this survey.")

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

        verify_image_integrity(absolute_path)
    except ValidationError:
        absolute_path.unlink(missing_ok=True)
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
        uploaded_by=uploaded_by,
    )

    if survey.status == DroneSurvey.Status.DRAFT:
        transition_status(survey=survey, new_status=DroneSurvey.Status.UPLOADING, actor=uploaded_by)

    return record
