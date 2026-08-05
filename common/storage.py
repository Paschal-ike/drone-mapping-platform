"""
Private (non-public) file storage shared by uploads/processing/viewers.

Files here are never served by Django's static/media handlers directly —
only through an authenticated, permission-checked view that streams them
back via FileResponse (see e.g. uploads.views.download_file).
"""
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.http import FileResponse
from django.core.exceptions import SuspiciousFileOperation

private_storage = FileSystemStorage(location=str(settings.PRIVATE_MEDIA_ROOT))


def resolve_private_path(relative_path: str) -> Path:
    """
    Resolve a path relative to PRIVATE_MEDIA_ROOT and guarantee the result is
    still inside that root — the core path-traversal defense for anything
    driven by a user-supplied or stored relative path (e.g. "../../../etc/passwd").
    """
    root = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
    candidate = (root / relative_path).resolve()
    if root not in candidate.parents and candidate != root:
        raise SuspiciousFileOperation(f"Path {relative_path!r} escapes private media root")
    return candidate


def stream_private_file(
    relative_path: str,
    download_name: str,
    content_type: str = "application/octet-stream",
    disposition: str = "attachment",
) -> FileResponse:
    absolute_path = resolve_private_path(relative_path)
    if not absolute_path.is_file():
        raise FileNotFoundError(relative_path)
    response = FileResponse(open(absolute_path, "rb"), content_type=content_type)
    response["Content-Disposition"] = f'{disposition}; filename="{download_name}"'
    return response
