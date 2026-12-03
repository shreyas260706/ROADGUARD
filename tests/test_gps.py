"""Unit tests for EXIF GPS extraction and coordinate validation."""

from __future__ import annotations

from io import BytesIO

from PIL import Image

from core.gps_extractor import extract_gps_from_bytes, validate_coordinates


def test_validate_coordinates_bounds() -> None:
    assert validate_coordinates(28.7041, 77.1025)[0] is True
    assert validate_coordinates(-95.0, 77.0)[0] is False
    assert validate_coordinates(28.0, 190.0)[0] is False
    assert validate_coordinates(None, 77.0)[0] is False


def test_extract_gps_handles_missing_exif_gracefully() -> None:
    buf = BytesIO()
    Image.new("RGB", (64, 64), color=(120, 120, 120)).save(buf, format="JPEG")
    res = extract_gps_from_bytes(buf.getvalue())
    assert res["found"] is False
    assert res["latitude"] is None
    assert res["longitude"] is None
    assert res["source"] == "none"


def test_extract_gps_handles_corrupt_bytes() -> None:
    res = extract_gps_from_bytes(b"not-an-image")
    assert res["found"] is False
    assert res["source"] == "none"
