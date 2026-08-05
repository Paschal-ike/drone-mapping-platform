"""
GPS/timestamp extraction from image EXIF data, using exifread rather than
trusting filenames or requiring the caller to know the TIFF/EXIF tag format.
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import exifread


@dataclass
class ExtractedMetadata:
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    altitude_meters: Decimal | None = None
    captured_at: datetime | None = None


def _ratio_to_decimal(value) -> Decimal:
    """exifread represents rationals as objects with .num/.den, not floats."""
    num = getattr(value, "num", None)
    den = getattr(value, "den", None)
    if num is not None and den:
        return Decimal(num) / Decimal(den)
    return Decimal(str(value))


def _ratio_to_decimal_degrees(values, ref: str) -> Decimal:
    degrees, minutes, seconds = (_ratio_to_decimal(v) for v in values)
    decimal_degrees = degrees + (minutes / 60) + (seconds / 3600)
    if ref in ("S", "W"):
        decimal_degrees = -decimal_degrees
    return decimal_degrees.quantize(Decimal("0.000001"))


def extract_metadata(path: Path) -> ExtractedMetadata:
    with open(path, "rb") as f:
        tags = exifread.process_file(f, details=False)

    result = ExtractedMetadata()

    lat_tag = tags.get("GPS GPSLatitude")
    lat_ref = tags.get("GPS GPSLatitudeRef")
    lon_tag = tags.get("GPS GPSLongitude")
    lon_ref = tags.get("GPS GPSLongitudeRef")
    if lat_tag and lat_ref and lon_tag and lon_ref:
        try:
            result.latitude = _ratio_to_decimal_degrees(lat_tag.values, str(lat_ref))
            result.longitude = _ratio_to_decimal_degrees(lon_tag.values, str(lon_ref))
        except (ValueError, ZeroDivisionError, ArithmeticError):
            pass

    alt_tag = tags.get("GPS GPSAltitude")
    if alt_tag:
        try:
            result.altitude_meters = _ratio_to_decimal(alt_tag.values[0]).quantize(Decimal("0.01"))
        except (ValueError, ZeroDivisionError, ArithmeticError, IndexError):
            pass

    captured_tag = tags.get("EXIF DateTimeOriginal") or tags.get("Image DateTime")
    if captured_tag:
        try:
            result.captured_at = datetime.strptime(str(captured_tag), "%Y:%m:%d %H:%M:%S")
        except ValueError:
            pass

    return result
