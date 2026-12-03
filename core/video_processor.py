"""Frame-sampled video inference processor for ROADGUARD AI."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import tempfile
from typing import Any, Callable

import cv2
import numpy as np

from core.detector import RoadDamageDetector
from utils.helpers import load_config


@dataclass
class VideoDetectionResult:
    """Aggregated detection outputs across sampled video frames."""

    detections: list[dict[str, Any]]
    frames_processed: int
    total_video_frames: int
    fps: float
    frame_interval: int
    frame_width: int
    frame_height: int
    keyframes: list[tuple[int, np.ndarray, int]] = field(default_factory=list)
    representative_bgr: np.ndarray | None = None
    annotated_video_path: str | None = None
    total_inference_ms: float = 0.0


def process_video_bytes(
    video_bytes: bytes,
    filename: str,
    detector: RoadDamageDetector,
    *,
    frame_interval: int | None = None,
    max_frames: int | None = None,
    conf: float | None = None,
    iou: float | None = None,
    export_annotated_video: bool = True,
    annotated_output_path: str | Path | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
) -> VideoDetectionResult:
    """Extract frames at configurable stride, run YOLOv8 inference, and aggregate detections."""
    if not detector.is_ready():
        raise RuntimeError(detector.load_error or "Detector is not ready.")

    cfg = load_config().get("upload", {})
    stride = max(1, int(frame_interval or cfg.get("default_frame_interval", 15)))
    cap_limit = max(1, int(max_frames or cfg.get("max_video_frames_to_process", 120)))

    suffix = Path(filename).suffix or ".mp4"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(video_bytes)
        temp_video_path = Path(tmp.name)

    cap = cv2.VideoCapture(str(temp_video_path))
    if not cap.isOpened():
        temp_video_path.unlink(missing_ok=True)
        raise ValueError(f"Could not open video stream '{filename}'.")

    writer: cv2.VideoWriter | None = None
    out_video_str: str | None = None

    try:
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
        if fps <= 0:
            fps = 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

        if export_annotated_video and annotated_output_path and width > 0 and height > 0:
            out_path = Path(annotated_output_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            out_fps = max(1.0, fps / stride)
            writer = cv2.VideoWriter(str(out_path), fourcc, out_fps, (width, height))
            if writer.isOpened():
                out_video_str = str(out_path)
            else:
                writer.release()
                writer = None

        all_detections: list[dict[str, Any]] = []
        keyframes: list[tuple[int, np.ndarray, int]] = []
        representative_bgr: np.ndarray | None = None
        best_weighted_score = -1.0
        total_ms = 0.0
        frames_processed = 0
        frame_idx = 0

        estimated_samples = (
            min(cap_limit, max(1, (total_frames + stride - 1) // stride))
            if total_frames > 0
            else cap_limit
        )

        while frames_processed < cap_limit:
            ok, frame = cap.read()
            if not ok:
                break

            if frame_idx % stride == 0:
                if width == 0 or height == 0:
                    height, width = frame.shape[:2]
                res = detector.predict_image(frame, conf=conf, iou=iou, frame_index=frame_idx)
                frames_processed += 1
                total_ms += res.inference_ms
                all_detections.extend(res.detections)

                frame_weight_sum = sum(d["weight"] * d["box_area"] for d in res.detections)
                if representative_bgr is None or frame_weight_sum > best_weighted_score:
                    best_weighted_score = frame_weight_sum
                    representative_bgr = res.annotated_bgr

                if len(keyframes) < 12 and (res.detections or len(keyframes) == 0):
                    keyframes.append((frame_idx, res.annotated_bgr, len(res.detections)))
                elif res.detections and len(keyframes) >= 12:
                    # Replace the lowest-detection keyframe if current frame has more damage
                    min_idx = min(range(len(keyframes)), key=lambda idx: keyframes[idx][2])
                    if len(res.detections) > keyframes[min_idx][2]:
                        keyframes[min_idx] = (frame_idx, res.annotated_bgr, len(res.detections))

                if writer is not None:
                    writer.write(res.annotated_bgr)

                if progress_callback is not None:
                    progress_callback(frames_processed, estimated_samples)

            frame_idx += 1

        if frames_processed == 0:
            raise ValueError("Video contained no readable frames.")

        keyframes.sort(key=lambda item: item[0])

        return VideoDetectionResult(
            detections=all_detections,
            frames_processed=frames_processed,
            total_video_frames=max(total_frames, frame_idx),
            fps=round(fps, 2),
            frame_interval=stride,
            frame_width=width,
            frame_height=height,
            keyframes=keyframes,
            representative_bgr=representative_bgr,
            annotated_video_path=out_video_str,
            total_inference_ms=round(total_ms, 2),
        )
    finally:
        if writer is not None:
            writer.release()
        cap.release()
        temp_video_path.unlink(missing_ok=True)
