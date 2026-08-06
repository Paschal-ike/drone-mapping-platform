from dataclasses import dataclass
from pathlib import Path

import numpy as np
from django.conf import settings
from django.core.exceptions import ValidationError
from PIL import Image
from pyproj import Transformer
from pyproj.exceptions import CRSError

MODEL_PIXEL_SCALE_TAG = 33550
MODEL_TIEPOINT_TAG = 33922
GEO_KEY_DIRECTORY_TAG = 34735

GEOGRAPHIC_TYPE_GEO_KEY = 2048
PROJECTED_CS_TYPE_GEO_KEY = 3072
USER_DEFINED = 32767

MAX_DISPLAY_DIMENSION = 4096


@dataclass
class GeoTiffBounds:
    south: float
    west: float
    north: float
    east: float
    # The file's own declared CRS before reprojection to WGS84 for the
    # viewer, e.g. "EPSG:32610" — kept for display/record-keeping.
    source_epsg: int

    def as_dict(self) -> dict:
        return {"south": self.south, "west": self.west, "north": self.north, "east": self.east}


def _parse_geo_keys(geo_key_directory) -> dict[int, int]:
    """geo_key_directory is a flat tuple of shorts: a 4-value header followed
    by repeated (KeyID, TIFFTagLocation, Count, Value) records. We only
    handle the common case (TIFFTagLocation == 0, i.e. the value is inline
    in the record) — that covers every mainstream photogrammetry exporter's
    ProjectedCSTypeGeoKey / GeographicTypeGeoKey."""
    keys: dict[int, int] = {}
    if len(geo_key_directory) < 4:
        return keys
    num_keys = geo_key_directory[3]
    for i in range(num_keys):
        offset = 4 + i * 4
        if offset + 4 > len(geo_key_directory):
            break
        key_id, tag_location, _count, value = geo_key_directory[offset : offset + 4]
        if tag_location == 0:
            keys[key_id] = value
    return keys


def read_geotiff_bounds(path: Path) -> GeoTiffBounds | None:
    try:
        with Image.open(path) as img:
            tags = getattr(img, "tag_v2", None)
            if tags is None or MODEL_PIXEL_SCALE_TAG not in tags or MODEL_TIEPOINT_TAG not in tags:
                return None

            scale_x, scale_y = tags[MODEL_PIXEL_SCALE_TAG][0], tags[MODEL_PIXEL_SCALE_TAG][1]
            tiepoint = tags[MODEL_TIEPOINT_TAG]
            origin_x, origin_y = tiepoint[3], tiepoint[4]
            width, height = img.size
            geo_key_directory = tuple(tags.get(GEO_KEY_DIRECTORY_TAG, ()))
    except Exception:
        return None

    if not scale_x or not scale_y:
        return None

    geo_keys = _parse_geo_keys(geo_key_directory)
    epsg_code = geo_keys.get(PROJECTED_CS_TYPE_GEO_KEY) or geo_keys.get(GEOGRAPHIC_TYPE_GEO_KEY)
    if not epsg_code or epsg_code == USER_DEFINED:
        return None

    left = origin_x
    top = origin_y
    right = left + width * scale_x
    bottom = top - height * scale_y

    if epsg_code != 4326:
        try:
            transformer = Transformer.from_crs(f"EPSG:{epsg_code}", "EPSG:4326", always_xy=True)
            left, bottom = transformer.transform(left, bottom)
            right, top = transformer.transform(right, top)
        except CRSError:
            return None

    return GeoTiffBounds(
        south=min(bottom, top),
        north=max(bottom, top),
        west=min(left, right),
        east=max(left, right),
        source_epsg=epsg_code,
    )


def ensure_safe_to_decode(size: tuple[int, int]) -> None:
    """
    Pillow has no streaming/tiled decoder for arbitrary TIFF compression, so
    rendering one to a web image needs the whole thing decoded into memory
    at once. Raise before attempting that rather than let the process crash
    with an unhelpful MemoryError partway through — see MAX_SAFE_DECODE_PIXELS.
    """
    width, height = size
    pixel_count = width * height
    if pixel_count > settings.MAX_SAFE_DECODE_PIXELS:
        raise ValidationError(
            f"This image is {pixel_count / 1e9:.2f} billion pixels — too large to safely decode into "
            f"memory on this server (limit is {settings.MAX_SAFE_DECODE_PIXELS / 1e9:.2f} billion pixels). "
            "Export a lower-resolution version, or raise MAX_SAFE_DECODE_PIXELS if this machine has more RAM."
        )


def render_geotiff_to_png(source_path: Path, dest_path: Path) -> None:
    """
    Downsamples a GeoTIFF and makes pure-black nodata borders (common for
    corridor surveys — a diagonal flight path inside an axis-aligned raster)
    transparent, saving a browser-displayable PNG for the Leaflet overlay.

    Decodes as RGB (not RGBA) for the expensive full-resolution step, since
    that's 25% less peak memory than RGBA — the alpha channel is only added
    afterwards, once the image has already been downsampled to a few
    thousand pixels wide and is cheap to work with.
    """
    with Image.open(source_path) as img:
        ensure_safe_to_decode(img.size)
        rgb = img.convert("RGB")
        rgb.thumbnail((MAX_DISPLAY_DIMENSION, MAX_DISPLAY_DIMENSION))

    rgba = rgb.convert("RGBA")
    data = np.array(rgba)
    black_areas = (data[..., 0] == 0) & (data[..., 1] == 0) & (data[..., 2] == 0)
    data[black_areas, 3] = 0
    Image.fromarray(data).save(dest_path, "PNG")
