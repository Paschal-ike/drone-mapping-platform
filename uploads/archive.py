"""
Safe extraction and smart deliverable-selection for uploaded .zip archives.

Photogrammetry tool output folders (DJI Terra, WebODM, etc.) routinely
contain thousands of files -- raw photos, intermediate reports, logs -- of
which only a handful are real deliverables (and, sometimes, a pre-rendered
Web Mercator tile pyramid). Rather than make the user pick through them via
the browser folder-picker -- which also burns through the per-file upload
rate limit on files that were never going to be accepted -- the whole
folder gets zipped and uploaded as one file, and this module sorts it out
server-side: extract safely, scan every file through the same validation
uploads.services.ingest_file uses, keep genuine matches, harvest a tile
pyramid if one exists, discard the rest.
"""
import shutil
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

from common.ply_convert import sniff_multi_texture_ply
from common.storage import resolve_private_path

_TILE_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}


def staging_zip_path(job_id: int) -> Path:
    """Deterministic scratch location for an in-progress import's uploaded
    .zip -- lives outside any survey's permanent storage since it's deleted
    once the import finishes."""
    return resolve_private_path(f"archive_staging/{job_id}.zip")


def staging_extract_dir(job_id: int) -> Path:
    return resolve_private_path(f"archive_staging/{job_id}_extracted")


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    """
    Extracts zip_path into dest_dir, guarding against zip bombs (entry count
    and total uncompressed size are checked before extracting anything) and
    zip-slip (each entry's resolved path must land inside dest_dir).
    """
    with zipfile.ZipFile(zip_path) as zf:
        infos = [info for info in zf.infolist() if not info.is_dir()]

        if len(infos) > settings.MAX_ARCHIVE_ENTRIES:
            raise ValidationError(
                f"Archive contains {len(infos)} files, exceeding the {settings.MAX_ARCHIVE_ENTRIES}-file limit."
            )

        total_uncompressed = sum(info.file_size for info in infos)
        max_bytes = settings.MAX_ARCHIVE_UNCOMPRESSED_MB * 1024 * 1024
        if total_uncompressed > max_bytes:
            raise ValidationError(
                f"Archive would expand to {total_uncompressed / 1e9:.2f}GB, exceeding the "
                f"{settings.MAX_ARCHIVE_UNCOMPRESSED_MB}MB uncompressed limit."
            )

        dest_root = dest_dir.resolve()
        for info in infos:
            target = (dest_root / info.filename).resolve()
            if target != dest_root and dest_root not in target.parents:
                raise ValidationError(f"Archive entry {info.filename!r} escapes the extraction directory.")

        zf.extractall(dest_root)


def find_tile_pyramid(root_dir: Path) -> Path | None:
    """
    Looks for a Web Mercator XYZ tile pyramid -- a directory whose immediate
    children are all numerically-named zoom-level directories, each holding
    numerically-named X directories, each holding numerically-named tile
    images (Y.png/Y.jpg). Matches e.g. DJI Terra's map/{z}/{x}/{y}.png
    output. Returns the pyramid's root (the directory containing the {z}
    directories), or None if nothing matches.
    """
    for candidate in sorted(p for p in root_dir.rglob("*") if p.is_dir()):
        zoom_dirs = [d for d in candidate.iterdir() if d.is_dir() and d.name.isdigit()]
        if len(zoom_dirs) < 2:
            # Require at least 2 zoom levels -- a single numerically-named
            # directory elsewhere in the archive isn't enough to call it a
            # pyramid.
            continue
        if _is_zoom_level_dir(zoom_dirs[0]):
            return candidate
    return None


def _is_zoom_level_dir(zoom_dir: Path) -> bool:
    x_dirs = [d for d in zoom_dir.iterdir() if d.is_dir() and d.name.isdigit()]
    if not x_dirs:
        return False
    return any(
        f.is_file() and f.stem.isdigit() and f.suffix.lower() in _TILE_IMAGE_EXTENSIONS
        for f in x_dirs[0].iterdir()
    )


def harvest_tile_pyramid(pyramid_root: Path, survey_id: int) -> tuple[str, int, int]:
    """Copies a detected tile pyramid into private storage under
    surveys/{id}/tiles/ and returns (relative_path, min_zoom, max_zoom).

    Copies only the numerically-named zoom-level directories themselves,
    not pyramid_root wholesale -- a real tool's map/ output directory (e.g.
    DJI Terra's) has the zoom directories sitting alongside sizeable
    unrelated sibling files (dsm.tif, result.tif, .prj/.tfw sidecars, logs),
    which are separately ingested as real UploadedFile deliverables and
    would otherwise get needlessly duplicated into the tile storage too.
    """
    zoom_dirs = sorted(
        (d for d in pyramid_root.iterdir() if d.is_dir() and d.name.isdigit()),
        key=lambda d: int(d.name),
    )
    min_zoom = int(zoom_dirs[0].name)
    max_zoom = int(zoom_dirs[-1].name)

    relative_path = f"surveys/{survey_id}/tiles"
    dest = resolve_private_path(relative_path)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for zoom_dir in zoom_dirs:
        shutil.copytree(zoom_dir, dest / zoom_dir.name)

    return relative_path, min_zoom, max_zoom


def find_ply_models(root_dir: Path) -> list[tuple[Path, list[str]]]:
    """Finds .ply files matching the multi-texture-atlas variant (see
    common.ply_convert) anywhere in the extracted archive. Returns a list of
    (ply_path, texture_filenames) pairs -- the textures are expected to sit
    alongside the .ply, matching how DJI Terra and similar tools lay out a
    textured export."""
    matches = []
    for path in root_dir.rglob("*.ply"):
        if not path.is_file():
            continue
        texture_filenames = sniff_multi_texture_ply(path)
        if texture_filenames:
            matches.append((path, texture_filenames))
    return matches


def cleanup_staging(job_id: int) -> None:
    zip_path = staging_zip_path(job_id)
    zip_path.unlink(missing_ok=True)
    extract_dir = staging_extract_dir(job_id)
    if extract_dir.exists():
        shutil.rmtree(extract_dir, ignore_errors=True)
