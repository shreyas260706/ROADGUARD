"""Unit tests for PDF report generation and input preprocessing."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image

from core.preprocessing import decode_image_bytes, validate_upload_file
from core.report_generator import generate_inspection_pdf


def test_validate_upload_file_checks_extension_and_size() -> None:
    ok, _ = validate_upload_file("road.jpg", 1024, kind="image")
    assert ok is True

    bad_ext, msg = validate_upload_file("road.exe", 1024, kind="image")
    assert bad_ext is False
    assert "Unsupported" in msg

    empty_file, _ = validate_upload_file("road.jpg", 0, kind="image")
    assert empty_file is False

    too_big, _ = validate_upload_file("road.jpg", 100 * 1024 * 1024, kind="image")
    assert too_big is False


def test_decode_image_bytes_roundtrip() -> None:
    buf = BytesIO()
    Image.new("RGB", (320, 240), color=(40, 80, 120)).save(buf, format="PNG")
    bgr, w, h = decode_image_bytes(buf.getvalue())
    assert (w, h) == (320, 240)
    assert bgr.shape == (240, 320, 3)


def test_generate_inspection_pdf_creates_valid_pdf(tmp_path: Path) -> None:
    img_path = tmp_path / "annotated.png"
    Image.new("RGB", (640, 480), color=(60, 60, 60)).save(img_path)

    inspection = {
        "id": 1,
        "inspection_code": "RG-TEST-001",
        "created_at": "2026-12-02 16:40:00 UTC",
        "source_type": "image",
        "source_filename": "sample_road.jpg",
        "image_width": 640,
        "image_height": 480,
        "frames_processed": 1,
        "total_detections": 1,
        "damage_burden": 0.05,
        "condition_score": 77.5,
        "condition_label": "Good",
        "priority_level": "Low — Routine Monitoring",
        "latitude": 28.7196,
        "longitude": 77.0661,
        "gps_source": "manual",
        "location_label": "MAIT Rohini",
        "annotated_image_path": str(img_path),
        "detections": [
            {
                "frame_index": 0,
                "class_code": "D40",
                "class_name": "Pothole",
                "confidence": 0.89,
                "x1": 100.0,
                "y1": 120.0,
                "x2": 220.0,
                "y2": 250.0,
                "box_area": 15600.0,
                "weight": 4.0,
            }
        ],
    }

    out_pdf = tmp_path / "report.pdf"
    generated = generate_inspection_pdf(inspection, output_path=out_pdf)
    assert generated.exists()
    assert generated.stat().st_size > 1000
    assert generated.read_bytes()[:4] == b"%PDF"
