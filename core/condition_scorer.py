"""Visual road condition scoring engine for ROADGUARD AI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from utils.helpers import load_config


@dataclass
class ConditionAssessment:
    """Structured output from the visual road-condition scoring engine."""

    damage_burden: float
    condition_score: float
    condition_label: str
    priority_level: str
    calibration_k: float
    total_detections: int
    reference_area_px: float
    class_summary: list[dict[str, Any]] = field(default_factory=list)
    formula_explanation: str = ""
    disclaimer: str = ""


class RoadConditionScorer:
    """Computes an explainable visual screening score (0-100) from detections."""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        cfg = config or load_config()
        scoring_cfg = cfg.get("scoring", {})
        model_cfg = cfg.get("model", {})

        self.calibration_k = float(scoring_cfg.get("calibration_k", 450.0))
        thresholds = scoring_cfg.get("thresholds", {})
        self.good_min = float(thresholds.get("good_min", 75.0))
        self.moderate_min = float(thresholds.get("moderate_min", 45.0))
        self.priority_map = scoring_cfg.get(
            "priority_map",
            {
                "Good": "Low — Routine Monitoring",
                "Moderate": "Medium — Scheduled Maintenance",
                "Poor": "High — Priority Inspection",
            },
        )
        self.disclaimer = cfg.get("app", {}).get(
            "disclaimer",
            "Academic visual screening prototype only — not a certified civil-engineering assessment.",
        )

        self.class_meta: dict[str, dict[str, Any]] = {}
        for cls_id, info in model_cfg.get("classes", {}).items():
            code = str(info["code"])
            self.class_meta[code] = {
                "class_id": int(cls_id),
                "code": code,
                "name": str(info["name"]),
                "weight": float(info["weight"]),
                "color": str(info.get("color", "#3B82F6")),
            }

    def classify_score(self, score: float) -> str:
        """Map numeric score (0-100) to Good, Moderate, or Poor."""
        if score >= self.good_min:
            return "Good"
        if score >= self.moderate_min:
            return "Moderate"
        return "Poor"

    def assess(
        self,
        detections: list[dict[str, Any]],
        image_width: int,
        image_height: int,
        *,
        frames_processed: int = 1,
    ) -> ConditionAssessment:
        """Compute damage burden B, Condition Score, and per-class breakdown."""
        frame_area = max(1, int(image_width) * int(image_height))
        frames = max(1, int(frames_processed))
        reference_area = float(frame_area * frames)

        grouped: dict[str, dict[str, Any]] = {}
        weighted_area_sum = 0.0

        for det in detections:
            code = str(det.get("class_code", "UNKNOWN"))
            meta = self.class_meta.get(code, {})
            weight = float(det.get("weight", meta.get("weight", 1.0)))
            box_area = max(0.0, float(det.get("box_area", 0.0)))
            conf = float(det.get("confidence", 0.0))

            weighted_contrib = weight * box_area
            weighted_area_sum += weighted_contrib

            if code not in grouped:
                grouped[code] = {
                    "class_code": code,
                    "class_name": str(det.get("class_name", meta.get("name", code))),
                    "weight": weight,
                    "count": 0,
                    "total_area_px": 0.0,
                    "weighted_area_px": 0.0,
                    "confidences": [],
                }
            bucket = grouped[code]
            bucket["count"] += 1
            bucket["total_area_px"] += box_area
            bucket["weighted_area_px"] += weighted_contrib
            bucket["confidences"].append(conf)

        damage_burden = weighted_area_sum / reference_area
        penalty = min(100.0, self.calibration_k * damage_burden)
        condition_score = round(max(0.0, 100.0 - penalty), 2)
        label = self.classify_score(condition_score)
        priority = str(self.priority_map.get(label, "Medium — Scheduled Maintenance"))

        class_summary: list[dict[str, Any]] = []
        for code, bucket in sorted(
            grouped.items(),
            key=lambda item: item[1]["weighted_area_px"],
            reverse=True,
        ):
            confs = bucket["confidences"]
            class_summary.append(
                {
                    "class_code": code,
                    "class_name": bucket["class_name"],
                    "weight": bucket["weight"],
                    "count": bucket["count"],
                    "avg_confidence": round(sum(confs) / len(confs), 3) if confs else 0.0,
                    "area_pct": round((bucket["total_area_px"] / reference_area) * 100.0, 3),
                    "weighted_contribution_pct": round(
                        min(100.0, self.calibration_k * (bucket["weighted_area_px"] / reference_area)),
                        2,
                    ),
                }
            )

        formula_text = (
            f"B = Sum(weight_i * box_area_i) / reference_area = {damage_burden:.6f}; "
            f"Score = 100 - min(100, {self.calibration_k:.1f} * {damage_burden:.6f}) = {condition_score:.2f}"
        )

        return ConditionAssessment(
            damage_burden=round(damage_burden, 6),
            condition_score=condition_score,
            condition_label=label,
            priority_level=priority,
            calibration_k=self.calibration_k,
            total_detections=len(detections),
            reference_area_px=reference_area,
            class_summary=class_summary,
            formula_explanation=formula_text,
            disclaimer=self.disclaimer,
        )
