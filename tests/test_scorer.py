"""Unit tests for RoadConditionScorer."""

from __future__ import annotations

from core.condition_scorer import RoadConditionScorer


def test_scorer_zero_detections_is_perfect_good() -> None:
    scorer = RoadConditionScorer()
    res = scorer.assess([], image_width=1000, image_height=1000)
    assert res.damage_burden == 0.0
    assert res.condition_score == 100.0
    assert res.condition_label == "Good"
    assert res.total_detections == 0


def test_scorer_weighted_burden_and_clamping() -> None:
    scorer = RoadConditionScorer()
    # One D40 (weight=4.0) covering 5% of a 1000x1000 image -> B = 4 * 0.05 = 0.20
    dets = [
        {
            "class_code": "D40",
            "class_name": "Pothole",
            "weight": 4.0,
            "box_area": 50_000.0,
            "confidence": 0.9,
        }
    ]
    res = scorer.assess(dets, image_width=1000, image_height=1000)
    assert abs(res.damage_burden - 0.20) < 1e-6
    expected = round(max(0.0, 100.0 - min(100.0, scorer.calibration_k * 0.20)), 2)
    assert res.condition_score == expected

    # Massive damage clamps cleanly at 0.0 (never negative)
    huge_dets = [{"class_code": "D40", "class_name": "Pothole", "weight": 4.0, "box_area": 900_000.0, "confidence": 0.9}]
    res_huge = scorer.assess(huge_dets, image_width=1000, image_height=1000)
    assert res_huge.condition_score == 0.0
    assert res_huge.condition_label == "Poor"


def test_scorer_video_frame_normalization() -> None:
    scorer = RoadConditionScorer()
    det = [{"class_code": "D00", "class_name": "Longitudinal Crack", "weight": 1.0, "box_area": 10_000.0, "confidence": 0.7}]
    single = scorer.assess(det, image_width=1000, image_height=1000, frames_processed=1)
    ten_frames = scorer.assess(det * 10, image_width=1000, image_height=1000, frames_processed=10)
    assert single.damage_burden == ten_frames.damage_burden
    assert single.condition_score == ten_frames.condition_score
