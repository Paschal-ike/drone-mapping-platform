from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

# Raw formats Pillow can't decode — extension/size checks only for these.
NON_DECODABLE_EXTENSIONS = {".dng"}


def validate_upload_metadata(uploaded_file) -> None:
    """Cheap checks that don't require reading the file body."""
    ext = Path(uploaded_file.name).suffix.lower()
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        raise ValidationError(f"File type '{ext}' is not allowed.")
    if uploaded_file.size == 0:
        raise ValidationError("File is empty.")
    max_bytes = settings.MAX_UPLOAD_FILE_SIZE_MB * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise ValidationError(f"File exceeds the {settings.MAX_UPLOAD_FILE_SIZE_MB}MB limit.")


def verify_image_integrity(path: Path) -> None:
    """
    Decode-based check that the file's actual content is a valid image,
    rather than trusting the client-supplied extension/Content-Type.
    """
    if path.suffix.lower() in NON_DECODABLE_EXTENSIONS:
        return
    try:
        with Image.open(path) as img:
            img.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError("File does not appear to be a valid image.") from exc
