"""YOLOv8 road damage detection engine (inference-only, UI-independent)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import time
from typing import Any

import cv2
import numpy as np

from utils.helpers import load_config, resolve_project_path


def _hex_to_bgr(hex_color: str) -> tuple[int, int, int]:
    """Convert '#RRGGBB' hex string to OpenCV BGR tuple."""
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return (59, 130, 246)
    r = int(cleaned[0:2], 16)
    g = int(cleaned[2:4], 16)
    b = int(cleaned[4:6], 16)
    return (b, g, r)


@dataclass
class DetectionResult:
    """Structured inference output for a single image or frame."""

    detections: list[dict[str, Any]]
    annotated_bgr: np.ndarray
    image_width: int
    image_height: int
    inference_ms: float
    model_weights: str
    frame_index: int = 0
    warnings: list[str] = field(default_factory=list)


class RoadDamageDetector:
    """Loads fine-tuned YOLOv8 weights and runs road damage inference."""

    def __init__(
        self,
        weights_path: str | Path | None = None,
        config: dict[str, Any] | None = None,
    ) -> None:
        self.config = config or load_config()
        model_cfg = self.config.get("model", {})
        raw_path = weights_path or model_cfg.get("weights_path", "models/best.pt")
        self.weights_path = resolve_project_path(raw_path)
        self.default_conf = float(model_cfg.get("conf_threshold", 0.25))
        self.default_iou = float(model_cfg.get("iou_threshold", 0.45))
        self.imgsz = int(model_cfg.get("imgsz", 640))

        self.class_map: dict[int, dict[str, Any]] = {}
        self.code_to_meta: dict[str, dict[str, Any]] = {}
        for cls_id, info in model_cfg.get("classes", {}).items():
            cid = int(cls_id)
            meta = {
                "class_id": cid,
                "code": str(info["code"]),
                "name": str(info["name"]),
                "weight": float(info.get("weight", 1.0)),
                "color": str(info.get("color", "#3B82F6")),
                "bgr": _hex_to_bgr(str(info.get("color", "#3B82F6"))),
            }
            self.class_map[cid] = meta
            self.code_to_meta[meta["code"]] = meta

        self._model: Any = None
        self.load_error: str | None = None
        self._load_model()

    def _load_model(self) -> None:
        """Load trained YOLOv8 weights strictly without substituting generic models."""
        if not self.weights_path.exists():
            self.load_error = (
                f"Fine-tuned road damage weights not found at '{self.weights_path}'. "
                "Run training/train.py to produce models/best.pt before running inference."
            )
            return

        try:
            from ultralytics import YOLO

            self._model = YOLO(str(self.weights_path))
            self.load_error = None
        except Exception as exc:
            self._model = None
            self.load_error = f"Failed to load YOLOv8 weights from '{self.weights_path}': {exc}"

    def is_ready(self) -> bool:
        """Return True if fine-tuned weights are loaded and ready for inference."""
        return self._model is not None and self.load_error is None

    def _resolve_class_meta(self, class_id: int, model_names: dict[int, str] | list[str] | None) -> dict[str, Any]:
        """Resolve class metadata using config.yaml and model class names."""
        raw_name = None
        if isinstance(model_names, dict):
            raw_name = model_names.get(class_id)
        elif isinstance(model_names, list) and 0 <= class_id < len(model_names):
            raw_name = model_names[class_id]

        if raw_name and str(raw_name) in self.code_to_meta:
            return self.code_to_meta[str(raw_name)]
        if class_id in self.class_map:
            return self.class_map[class_id]
        return {
            "class_id": class_id,
            "code": str(raw_name or f"CLS{class_id}"),
            "name": str(raw_name or f"Class {class_id}"),
            "weight": 1.0,
            "color": "#3B82F6",
            "bgr": (246, 130, 59),
        }

    def annotate_image(
        self,
        image_bgr: np.ndarray,
        detections: list[dict[str, Any]],
    ) -> np.ndarray:
        """Draw high-contrast bounding boxes and class/confidence labels on BGR image."""
        canvas = image_bgr.copy()
        height, width = canvas.shape[:2]
        thickness = max(2, int(round(min(width, height) / 320)))
        font_scale = max(0.45, min(0.85, min(width, height) / 900.0))

        for det in detections:
            x1 = int(round(det["x1"]))
            y1 = int(round(det["y1"]))
            x2 = int(round(det["x2"]))
            y2 = int(round(det["y2"]))
            color = det.get("bgr") or _hex_to_bgr(det.get("color", "#3B82F6"))

            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, thickness)
            label = f"{det['class_code']} {det['class_name']} {det['confidence']:.2f}"
            (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 2)
            label_y1 = max(0, y1 - th - baseline - 6)
            label_y2 = max(th + baseline + 6, y1)
            cv2.rectangle(canvas, (x1, label_y1), (min(width - 1, x1 + tw + 8), label_y2), color, -1)
            cv2.putText(
                canvas,
                label,
                (x1 + 4, label_y2 - baseline - 3),
                cv2.FONT_HERSHEY_SIMPLEX,
                font_scale,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )
        return canvas

    def predict_image(
        self,
        image_bgr: np.ndarray,
        *,
        conf: float | None = None,
        iou: float | None = None,
        frame_index: int = 0,
    ) -> DetectionResult:
        """Run object detection on an OpenCV BGR image."""
        if not self.is_ready():
            raise RuntimeError(self.load_error or "Model is not loaded.")

        if image_bgr is None or image_bgr.size == 0:
            raise ValueError("Input image is empty.")

        height, width = image_bgr.shape[:2]
        conf_val = self.default_conf if conf is None else float(conf)
        iou_val = self.default_iou if iou is None else float(iou)

        t0 = time.perf_counter()
        results = self._model.predict(
            source=image_bgr,
            conf=conf_val,
            iou=iou_val,
            imgsz=self.imgsz,
            verbose=False,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        detections: list[dict[str, Any]] = []
        if results:
            res = results[0]
            model_names = getattr(res, "names", None) or getattr(self._model, "names", None)
            boxes = res.boxes
            if boxes is not None and len(boxes) > 0:
                xyxy_list = boxes.xyxy.cpu().tolist()
                conf_list = boxes.conf.cpu().tolist()
                cls_list = boxes.cls.cpu().tolist()

                for xyxy, score, cls_raw in zip(xyxy_list, conf_list, cls_list):
                    x1, y1, x2, y2 = [float(v) for v in xyxy]
                    x1 = max(0.0, min(float(width), x1))
                    y1 = max(0.0, min(float(height), y1))
                    x2 = max(0.0, min(float(width), x2))
                    y2 = max(0.0, min(float(height), y2))
                    box_w = max(0.0, x2 - x1)
                    box_h = max(0.0, y2 - y1)
                    area = box_w * box_h
                    if area <= 0.0:
                        continue

                    cid = int(cls_raw)
                    meta = self._resolve_class_meta(cid, model_names)
                    detections.append(
                        {
                            "frame_index": int(frame_index),
                            "class_id": cid,
                            "class_code": meta["code"],
                            "class_name": meta["name"],
                            "confidence": round(float(score), 4),
                            "x1": round(x1, 2),
                            "y1": round(y1, 2),
                            "x2": round(x2, 2),
                            "y2": round(y2, 2),
                            "box_area": round(area, 2),
                            "weight": meta["weight"],
                            "color": meta["color"],
                            "bgr": meta["bgr"],
                        }
                    )

        annotated = self.annotate_image(image_bgr, detections)
        warnings_list: list[str] = []
        if not detections:
            warnings_list.append("No road damage detected above the current confidence threshold.")

        return DetectionResult(
            detections=detections,
            annotated_bgr=annotated,
            image_width=width,
            image_height=height,
            inference_ms=elapsed_ms,
            model_weights=str(self.weights_path),
            frame_index=frame_index,
            warnings=warnings_list,
        )
