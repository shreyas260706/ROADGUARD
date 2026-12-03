"""EXIF GPS metadata extraction and coordinate validation."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from PIL import ExifTags, Image

GPS_IFD_TAG = 0x8825


def _rational_to_float(val: Any) -> float:
    """Convert PIL IFDRational or (num, den) tuple into a float."""
    if isinstance(val, (tuple, list)) and len(val) == 2:
        num, den = val
        return float(num) / float(den) if den else 0.0
    return float(val)


def _dms_to_decimal(dms: Any, ref: str) -> float | None:
    """Convert degrees/minutes/seconds EXIF tuple and hemisphere ref to decimal degrees."""
    if not dms or len(dms) != 3:
        return None
    deg = _rational_to_float(dms[0])
    minutes = _rational_to_float(dms[1])
    seconds = _rational_to_float(dms[2])
    decimal = deg + (minutes / 60.0) + (seconds / 3600.0)
    if str(ref).upper() in ("S", "W"):
        decimal = -abs(decimal)
    return round(decimal, 6)


def validate_coordinates(lat: float | None, lon: float | None) -> tuple[bool, str]:
    """Validate geographic latitude and longitude bounds."""
    if lat is None or lon is None:
        return False, "Latitude and longitude must both be provided."
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False, "Coordinates must be numeric."
    if not (-90.0 <= lat_f <= 90.0):
        return False, "Latitude must be between -90 and 90."
    if not (-180.0 <= lon_f <= 180.0):
        return False, "Longitude must be between -180 and 180."
    return True, "OK"


def extract_gps_from_bytes(image_bytes: bytes) -> dict[str, Any]:
    """Extract GPS latitude/longitude from image EXIF metadata if present."""
    empty_result = {
        "found": False,
        "latitude": None,
        "longitude": None,
        "source": "none",
        "message": "No EXIF GPS metadata found in image.",
    }

    try:
        with Image.open(BytesIO(image_bytes)) as img:
            exif = img.getexif()
            if not exif:
                return empty_result

            gps_raw: dict[Any, Any] | None = None
            try:
                gps_ifd = exif.get_ifd(GPS_IFD_TAG)
                if gps_ifd:
                    gps_raw = dict(gps_ifd)
            except Exception:
                gps_raw = None

            if not gps_raw and hasattr(img, "_getexif"):
                legacy = img._getexif() or {}
                for tag_id, value in legacy.items():
                    if ExifTags.TAGS.get(tag_id) == "GPSInfo" and isinstance(value, dict):
                        gps_raw = value
                        break

            if not gps_raw:
                return empty_result

            gps_parsed = {
                ExifTags.GPSTAGS.get(k, k): v
                for k, v in gps_raw.items()
            }

            lat_dms = gps_parsed.get("GPSLatitude")
            lat_ref = gps_parsed.get("GPSLatitudeRef", "N")
            lon_dms = gps_parsed.get("GPSLongitude")
            lon_ref = gps_parsed.get("GPSLongitudeRef", "E")

            if not lat_dms or not lon_dms:
                return empty_result

            lat = _dms_to_decimal(lat_dms, str(lat_ref))
            lon = _dms_to_decimal(lon_dms, str(lon_ref))
            ok, msg = validate_coordinates(lat, lon)
            if not ok:
                return {
                    "found": False,
                    "latitude": None,
                    "longitude": None,
                    "source": "none",
                    "message": f"Invalid EXIF GPS coordinates: {msg}",
                }

            return {
                "found": True,
                "latitude": lat,
                "longitude": lon,
                "source": "exif",
                "message": f"Extracted EXIF GPS ({lat:.5f}, {lon:.5f}).",
            }
    except Exception as exc:
        return {
            "found": False,
            "latitude": None,
            "longitude": None,
            "source": "none",
            "message": f"Unable to read EXIF metadata: {exc}",
        }
