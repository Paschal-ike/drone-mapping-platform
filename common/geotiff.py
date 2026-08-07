from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyvips
from PIL import Image
from pyproj import Transformer
from pyproj.exceptions import CRSError

MODEL_PIXEL_SCALE_TAG = 33550
MODEL_TIEPOINT_TAG = 33922
GEO_KEY_DIRECTORY_TAG = 34735

GEOGRAPHIC_TYPE_GEO_KEY = 2048
PROJECTED_CS_TYPE_GEO_KEY = 3072
USER_DEFINED = 32767

MAX_DISPLAY_DIMENSION = 8192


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


def render_geotiff_to_png(source_path: Path, dest_path: Path) -> None:
    # 1. Fast, low-memory thumbnail directly from disk file stream
    small = pyvips.Image.thumbnail(
        str(source_path), MAX_DISPLAY_DIMENSION,
        height=MAX_DISPLAY_DIMENSION, size=pyvips.enums.Size.DOWN,
    )
    
    # 2. Extract memory buffer into a NumPy structure
    arr = np.ndarray(
        buffer=small.write_to_memory(),
        dtype=np.uint8,
        shape=[small.height, small.width, small.bands],
    )
    
    # 3. Force a true writable COPY to prevent "read-only memory" crashes
    rgb = (arr[..., :3] if arr.shape[2] >= 3 else np.repeat(arr[..., :1], 3, axis=2)).copy()
    
    # 4. Construct RGBA matrix
    rgba = np.dstack([rgb, np.full(rgb.shape[:2], 255, dtype=np.uint8)])
    
    # 5. Mask pure black edges transparently
    black = (rgba[..., 0] == 0) & (rgba[..., 1] == 0) & (rgba[..., 2] == 0)
    rgba[black, 3] = 0
    
    # 6. Save directly via Pillow
    Image.fromarray(rgba, "RGBA").save(dest_path, "PNG")

