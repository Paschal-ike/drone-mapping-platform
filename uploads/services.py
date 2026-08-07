import hashlib
import logging
import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accounts.models import User
from audit.models import AuditLogEntry
from audit.services import log_event
from common.ply_convert import convert_ply_to_glb
from common.storage import resolve_private_path
from surveys.models import DroneSurvey
from surveys.services import transition_status
from uploads import archive
from uploads.models import ArchiveImportJob, UploadedFile
from uploads.permissions import can_upload_to_survey
from uploads.validators import classify_and_verify, validate_upload_metadata

logger = logging.getLogger(__name__)


def _finalize_ingest(
    *, survey: DroneSurvey, original_name: str, relative_path: str, size: int, sha256_hex: str,
    content_type: str, kind: str, uploaded_by: User,
) -> UploadedFile:
    duplicate_of = (
        UploadedFile.objects.filter(survey=survey, sha256=sha256_hex)
        .order_by("created_at")
        .first()
    )

    record = UploadedFile.objects.create(
        survey=survey,
        original_filename=original_name,
        stored_path=relative_path,
        size_bytes=size,
        sha256=sha256_hex,
        content_type=content_type,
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

    return _finalize_ingest(
        survey=survey,
        original_name=original_name,
        relative_path=relative_path,
        size=size,
        sha256_hex=hasher.hexdigest(),
        content_type=uploaded_file.content_type or "",
        kind=kind,
        uploaded_by=uploaded_by,
    )


def ingest_extracted_file(
    *, survey: DroneSurvey, source_path: Path, original_name: str, uploaded_by: User,
) -> UploadedFile | None:
    """
    Like ingest_file, but for a file that's already on disk (extracted from
    an uploaded .zip -- see uploads.archive) rather than a Django
    UploadedFile stream. Returns None for a file that isn't a valid
    deliverable instead of raising: scanning an archive routinely means
    checking thousands of files that were never meant to be uploads (raw
    photos, reports, logs), so a rejection here is routine, not worth an
    UPLOAD_FAILED audit entry per file the way a direct single-file upload
    rejection is.
    """
    ext = source_path.suffix.lower()
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        return None
    size = source_path.stat().st_size
    if size == 0:
        return None
    max_bytes = settings.MAX_UPLOAD_FILE_SIZE_MB * 1024 * 1024
    if size > max_bytes:
        return None

    relative_path = f"surveys/{survey.id}/{uuid.uuid4().hex}{ext}"
    absolute_path = resolve_private_path(relative_path)
    absolute_path.parent.mkdir(parents=True, exist_ok=True)

    hasher = hashlib.sha256()
    with open(source_path, "rb") as src, open(absolute_path, "wb") as dest:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            hasher.update(chunk)
            dest.write(chunk)

    try:
        kind = classify_and_verify(absolute_path)
    except ValidationError:
        absolute_path.unlink(missing_ok=True)
        return None

    return _finalize_ingest(
        survey=survey,
        original_name=original_name,
        relative_path=relative_path,
        size=size,
        sha256_hex=hasher.hexdigest(),
        content_type="",
        kind=kind,
        uploaded_by=uploaded_by,
    )


def start_archive_import(*, survey: DroneSurvey, uploaded_file, uploaded_by: User) -> ArchiveImportJob:
    """Saves the uploaded .zip to a staging location and creates a tracking
    job; the actual extraction/scan runs async -- see run_archive_import,
    invoked from uploads.tasks.import_archive."""
    if not can_upload_to_survey(uploaded_by, survey):
        raise PermissionDenied("You do not have permission to upload files to this survey.")

    original_name = Path(uploaded_file.name).name
    if Path(uploaded_file.name).suffix.lower() != ".zip":
        raise ValidationError("Archive must be a .zip file.")
    if uploaded_file.size == 0:
        raise ValidationError("Archive is empty.")
    max_bytes = settings.MAX_ARCHIVE_UPLOAD_SIZE_MB * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise ValidationError(f"Archive exceeds the {settings.MAX_ARCHIVE_UPLOAD_SIZE_MB}MB limit.")

    job = ArchiveImportJob.objects.create(
        survey=survey, triggered_by=uploaded_by, original_filename=original_name,
    )

    zip_path = archive.staging_zip_path(job.id)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with open(zip_path, "wb") as dest:
        for chunk in uploaded_file.chunks():
            dest.write(chunk)

    return job


def run_archive_import(job: ArchiveImportJob) -> None:
    """The extraction/scan/harvest work itself -- called from the Celery
    task. Scans every extracted file with a candidate extension through the
    same validation a direct upload goes through, keeps genuine deliverable
    matches, harvests a tile pyramid if one is found, and discards the rest."""
    job.status = ArchiveImportJob.Status.RUNNING
    job.started_at = timezone.now()
    job.save(update_fields=["status", "started_at", "updated_at"])

    survey = job.survey
    zip_path = archive.staging_zip_path(job.id)
    extract_dir = archive.staging_extract_dir(job.id)

    try:
        extract_dir.mkdir(parents=True, exist_ok=True)
        archive.safe_extract_zip(zip_path, extract_dir)

        candidate_exts = set(settings.ALLOWED_UPLOAD_EXTENSIONS)
        scanned = 0
        kept = 0
        for path in extract_dir.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() == ".ply":
                # Counted separately below (find_ply_models) -- avoid
                # double-counting it here since it isn't in
                # ALLOWED_UPLOAD_EXTENSIONS and would otherwise just fall
                # through as an uncounted-as-kept "scan".
                continue
            scanned += 1
            if path.suffix.lower() not in candidate_exts:
                continue
            record = ingest_extracted_file(
                survey=survey, source_path=path, original_name=path.name, uploaded_by=job.triggered_by,
            )
            if record is not None:
                kept += 1

        for ply_path, texture_filenames in archive.find_ply_models(extract_dir):
            scanned += 1
            converted_glb = extract_dir / f"{ply_path.stem}_converted.glb"
            try:
                convert_ply_to_glb(ply_path, ply_path.parent, texture_filenames, converted_glb)
                record = ingest_extracted_file(
                    survey=survey,
                    source_path=converted_glb,
                    original_name=f"{ply_path.stem}.glb",
                    uploaded_by=job.triggered_by,
                )
                if record is not None:
                    kept += 1
            except Exception:
                # A single malformed/unusual PLY shouldn't sink an otherwise
                # successful import -- the real deliverables scanned above
                # are still worth keeping.
                logger.exception("PLY-to-GLB conversion failed for %s (job %s)", ply_path, job.id)

        tile_found = False
        pyramid_root = archive.find_tile_pyramid(extract_dir)
        if pyramid_root is not None:
            tile_path, min_zoom, max_zoom = archive.harvest_tile_pyramid(pyramid_root, survey.id)
            survey.tile_path = tile_path
            survey.tile_min_zoom = min_zoom
            survey.tile_max_zoom = max_zoom
            survey.save(update_fields=["tile_path", "tile_min_zoom", "tile_max_zoom", "updated_at"])
            tile_found = True

        job.files_scanned = scanned
        job.files_kept = kept
        job.files_skipped = scanned - kept
        job.tile_pyramid_found = tile_found
        job.status = ArchiveImportJob.Status.SUCCEEDED
        job.finished_at = timezone.now()
        job.save(
            update_fields=[
                "files_scanned", "files_kept", "files_skipped", "tile_pyramid_found",
                "status", "finished_at", "updated_at",
            ]
        )

        log_event(
            actor=job.triggered_by,
            action=AuditLogEntry.Action.UPLOAD,
            description=(
                f"Imported archive “{job.original_filename}” to survey “{survey.name}”: "
                f"{kept} file(s) kept, {scanned - kept} skipped"
                + (", tile pyramid found" if tile_found else "")
            ),
            target=survey,
            project=survey.project,
        )
    except Exception as exc:
        job.status = ArchiveImportJob.Status.FAILED
        job.error_message = str(exc) or type(exc).__name__
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "error_message", "finished_at", "updated_at"])
        raise
    finally:
        archive.cleanup_staging(job.id)
