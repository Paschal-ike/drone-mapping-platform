from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

from common.geotiff import read_geotiff_bounds
from common.glb import is_valid_glb, is_valid_gltf_json

# PIL's "F" mode is 32-bit floating point -- essentially never used for
# actual photography (cameras produce integer digital counts), but exactly
# how continuous scalar data like elevation gets stored. A DSM/DTM export
# is a valid georeferenced TIFF just like a real orthomosaic, so georeferencing
# alone can't tell them apart -- see classify_and_verify.
_NON_PHOTOGRAPHIC_TIFF_MODES = {"F"}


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
    ext = path.suffix.lower()

    if ext in {".tif", ".tiff"}:
        try:
            with Image.open(path) as img:
                mode = img.mode
                img.verify()
        except (UnidentifiedImageError, OSError) as exc:
            raise ValidationError("File does not appear to be a valid TIFF image.") from exc
        if mode in _NON_PHOTOGRAPHIC_TIFF_MODES:
            raise ValidationError(
                "This TIFF looks like single-channel elevation/scientific data (e.g. a DSM/DTM export), "
                "not photographic imagery, so it can't be used as an orthomosaic."
            )
        if read_geotiff_bounds(path) is None:
            raise ValidationError(
                "This TIFF doesn't contain GeoTIFF georeferencing data, so it can't be used as an orthomosaic."
            )
        return "orthomosaic"

    if ext == ".glb":
        if not is_valid_glb(path):
            raise ValidationError("File does not appear to be a valid GLB 3D model.")
        return "model"

    if ext == ".json":
        if not is_valid_gltf_json(path):
            raise ValidationError(
                "This JSON file doesn't look like a glTF 3D model (expected a top-level "
                "\"asset\" object with a \"2.x\" version)."
            )
        return "model"

    raise ValidationError(f"Unsupported file type '{ext}'.")