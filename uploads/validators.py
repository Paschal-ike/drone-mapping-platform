from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

from common.geotiff import ensure_safe_to_decode, read_geotiff_bounds
from common.glb import is_valid_glb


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


def classify_and_verify(path: Path) -> str:
    """
    Confirms the file's actual content is a deliverable we can use and
    returns which kind: "orthomosaic" or "model". We don't just check the
    extension is allowed — a non-georeferenced TIFF or a malformed GLB is
    rejected outright rather than stored uselessly.
    """
    ext = path.suffix.lower()

    if ext in {".tif", ".tiff"}:
        try:
            with Image.open(path) as img:
                img.verify()
            # verify() invalidates the image for further use, so re-open —
            # reading .size is cheap (just the header, no pixel decode).
            with Image.open(path) as img:
                ensure_safe_to_decode(img.size)
        except (UnidentifiedImageError, OSError) as exc:
            raise ValidationError("File does not appear to be a valid TIFF image.") from exc
        if read_geotiff_bounds(path) is None:
            raise ValidationError(
                "This TIFF doesn't contain GeoTIFF georeferencing data, so it can't be used as an orthomosaic."
            )
        return "orthomosaic"

    if ext == ".glb":
        if not is_valid_glb(path):
            raise ValidationError("File does not appear to be a valid GLB 3D model.")
        return "model"

    raise ValidationError(f"Unsupported file type '{ext}'.")
