"""Tests for frame-strided video processing and end-to-end pipeline integration."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from core.condition_scorer import RoadConditionScorer
from core.detector import DetectionResult, RoadDamageDetector
from core.preprocessing import decode_image_bytes
from core.report_generator import generate_inspection_pdf
from core.video_processor import process_video_bytes
from database.db import init_db
from database.operations import create_inspection, get_inspection

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class _StubDetector:
    """Minimal detector stub for deterministic video stride unit testing."""

    weights_path = Path("models/best.pt")

    def is_ready(self) -> bool:
        return True

    @property
    def load_error(self) -> str | None:
        return None

    def predict_image(
        self,
        image_bgr: np.ndarray,
        *,
        conf: float | None = None,
        iou: float | None = None,
        frame_index: int = 0,
    ) -> DetectionResult:
        h, w = image_bgr.shape[:2]
        dets = [
            {
                "frame_index": frame_index,
                "class_id": 3,
                "class_code": "D40",
                "class_name": "Pothole",
                "confidence": 0.78,
                "x1": 20.0,
                "y1": 20.0,
                "x2": 100.0,
                "y2": 100.0,
                "box_area": 6400.0,
                "weight": 4.0,
                "color": "#EF4444",
            }
        ]
        annotated = image_bgr.copy()
        cv2.rectangle(annotated, (20, 20), (100, 100), (68, 68, 239), 2)
        return DetectionResult(
            detections=dets,
            annotated_bgr=annotated,
            image_width=w,
            image_height=h,
            inference_ms=5.0,
            model_weights=str(self.weights_path),
            frame_index=frame_index,
        )


def _make_sample_mp4(path: Path, *, num_frames: int = 25, width: int = 320, height: int = 240) -> bytes:
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, 10.0, (width, height))
    assert writer.isOpened(), "Failed to create synthetic test MP4 video"
    for i in range(num_frames):
        frame = np.full((height, width, 3), (40, 45, 50), dtype=np.uint8)
        cv2.putText(frame, f"F{i}", (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (220, 220, 220), 2)
        writer.write(frame)
    writer.release()
    return path.read_bytes()


def test_process_video_bytes_frame_sampling_and_export(tmp_path: Path) -> None:
    src_mp4 = tmp_path / "sample.mp4"
    out_mp4 = tmp_path / "annotated.mp4"
    vid_bytes = _make_sample_mp4(src_mp4, num_frames=25, width=320, height=240)

    stub = _StubDetector()
    res = process_video_bytes(
        vid_bytes,
        "sample.mp4",
        stub,  # type: ignore[arg-type]
        frame_interval=10,
        max_frames=10,
        export_annotated_video=True,
        annotated_output_path=out_mp4,
    )

    # Frames 0, 10, 20 -> 3 sampled frames
    assert res.frames_processed == 3
    assert len(res.detections) == 3
    assert len(res.keyframes) == 3
    assert res.representative_bgr is not None
    assert out_mp4.exists() and out_mp4.stat().st_size > 0

    scorer = RoadConditionScorer()
    assess = scorer.assess(res.detections, res.frame_width, res.frame_height, frames_processed=res.frames_processed)
    assert 0.0 <= assess.condition_score <= 100.0
    assert assess.reference_area_px == float(320 * 240 * 3)
    assert assess.total_detections == 3


@pytest.mark.skipif(not (PROJECT_ROOT / "models" / "best.pt").exists(), reason="models/best.pt not present")
def test_end_to_end_real_weights_pipeline(tmp_path: Path) -> None:
    detector = RoadDamageDetector()
    assert detector.is_ready() is True

    val_dir = PROJECT_ROOT / "data" / "yolo_india" / "images" / "val"
    sample_imgs = sorted(val_dir.glob("*.jpg")) if val_dir.exists() else []
    if sample_imgs:
        raw_bytes = sample_imgs[0].read_bytes()
        filename = sample_imgs[0].name
        bgr, w, h = decode_image_bytes(raw_bytes)
    else:
        bgr = np.full((480, 640, 3), 80, dtype=np.uint8)
        w, h = 640, 480
        filename = "synthetic_road.jpg"

    det_res = detector.predict_image(bgr, conf=0.25)
    assert det_res.image_width == w and det_res.image_height == h
    assert det_res.annotated_bgr.shape == (h, w, 3)

    scorer = RoadConditionScorer()
    assess = scorer.assess(det_res.detections, w, h)

    db_path = tmp_path / "integration.db"
    init_db(db_path)
    annot_path = tmp_path / "annot.png"
    cv2.imwrite(str(annot_path), det_res.annotated_bgr)

    rec_id, code = create_inspection(
        source_type="image",
        source_filename=filename,
        image_width=w,
        image_height=h,
        frames_processed=1,
        detections=det_res.detections,
        damage_burden=assess.damage_burden,
        condition_score=assess.condition_score,
        condition_label=assess.condition_label,
        priority_level=assess.priority_level,
        latitude=28.7196,
        longitude=77.0661,
        gps_source="preset",
        location_label="MAIT Rohini Sector-22, Delhi",
        annotated_image_path=str(annot_path),
        model_weights=det_res.model_weights,
        db_path=db_path,
    )
    record = get_inspection(rec_id, db_path=db_path)
    assert record is not None and record["inspection_code"] == code
    pdf_path = generate_inspection_pdf(record, output_path=tmp_path / f"{code}.pdf")
    assert pdf_path.exists() and pdf_path.read_bytes()[:4] == b"%PDF"
