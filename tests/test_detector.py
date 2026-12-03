"""Unit tests for RoadDamageDetector (missing weights, inference, empty detections)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from core.detector import RoadDamageDetector


def test_detector_missing_weights_graceful(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.pt"
    detector = RoadDamageDetector(weights_path=missing)
    assert detector.is_ready() is False
    assert detector.load_error is not None
    assert "not found" in detector.load_error.lower()

    dummy = np.zeros((100, 100, 3), dtype=np.uint8)
    with pytest.raises(RuntimeError):
        detector.predict_image(dummy)


def test_detector_annotation_handles_empty_and_valid_boxes(tmp_path: Path) -> None:
    detector = RoadDamageDetector(weights_path=tmp_path / "missing.pt")
    img = np.zeros((240, 320, 3), dtype=np.uint8)

    empty_annot = detector.annotate_image(img, [])
    assert empty_annot.shape == img.shape
    assert np.array_equal(empty_annot, img)

    dets = [
        {
            "class_code": "D40",
            "class_name": "Pothole",
            "confidence": 0.88,
            "x1": 20.0,
            "y1": 30.0,
            "x2": 120.0,
            "y2": 130.0,
            "color": "#EF4444",
        }
    ]
    annotated = detector.annotate_image(img, dets)
    assert annotated.shape == img.shape
    assert not np.array_equal(annotated, img)
