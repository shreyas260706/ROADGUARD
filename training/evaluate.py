"""Evaluate trained YOLOv8n model, record real metrics, and calibrate condition scorer K."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys

import numpy as np
import pandas as pd
from ultralytics import YOLO
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.condition_scorer import RoadConditionScorer
from core.detector import RoadDamageDetector
from core.preprocessing import decode_image_bytes


def calibrate_scorer_k(
    detector: RoadDamageDetector,
    val_images_dir: Path,
    config_path: Path,
    *,
    sample_limit: int = 300,
) -> dict:
    """Compute empirical damage burden B across validation images and calibrate K."""
    scorer = RoadConditionScorer()
    img_paths = sorted(
        [p for p in val_images_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
    )[:sample_limit]

    burdens: list[float] = []
    positive_burdens: list[float] = []
    for p in img_paths:
        bgr, w, h = decode_image_bytes(p.read_bytes())
        res = detector.predict_image(bgr)
        assessment = scorer.assess(res.detections, w, h)
        burdens.append(assessment.damage_burden)
        if res.detections:
            positive_burdens.append(assessment.damage_burden)

    if positive_burdens:
        median_b = float(np.median(positive_burdens))
        p75_b = float(np.percentile(positive_burdens, 75))
        p90_b = float(np.percentile(positive_burdens, 90))
        # Calibrate K so the 75th-percentile damaged road image lands near the Moderate/Poor boundary (45),
        # i.e. penalty ~= 55 -> K = 55 / p75_b, clamped to a sensible range.
        calibrated_k = round(min(2500.0, max(50.0, 55.0 / max(p75_b, 1e-4))), 1)
    else:
        median_b = p75_b = p90_b = 0.0
        calibrated_k = scorer.calibration_k

    with config_path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg.setdefault("scoring", {})["calibration_k"] = calibrated_k
    cfg["scoring"]["calibrated"] = True
    with config_path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, sort_keys=False)

    return {
        "samples_evaluated": len(img_paths),
        "samples_with_detections": len(positive_burdens),
        "median_burden_positive": round(median_b, 6),
        "p75_burden_positive": round(p75_b, 6),
        "p90_burden_positive": round(p90_b, 6),
        "calibrated_k": calibrated_k,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate ROADGUARD YOLOv8n weights and calibrate K.")
    parser.add_argument("--weights", type=Path, default=PROJECT_ROOT / "models" / "best.pt")
    parser.add_argument("--data", type=Path, default=PROJECT_ROOT / "training" / "road_damage.yaml")
    parser.add_argument("--run-dir", type=Path, default=PROJECT_ROOT / "training" / "runs" / "yolov8n_rdd2022_india")
    parser.add_argument("--val-images", type=Path, default=None)
    parser.add_argument("--device", type=str, default="mps")
    parser.add_argument("--calibrate-limit", type=int, default=300)
    args = parser.parse_args()

    if not args.weights.exists():
        raise FileNotFoundError(f"Model weights not found at {args.weights}")

    model = YOLO(str(args.weights))
    metrics = model.val(
        data=str(args.data),
        imgsz=640,
        device=args.device,
        project=str(PROJECT_ROOT / "training" / "runs"),
        name="eval_val",
        exist_ok=True,
        plots=True,
    )

    precision = float(metrics.box.mp)
    recall = float(metrics.box.mr)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    map50 = float(metrics.box.map50)
    map50_95 = float(metrics.box.map)

    per_class = []
    names = model.names
    for idx, cls_idx in enumerate(metrics.box.ap_class_index):
        p_c, r_c, ap50_c, ap_c = metrics.box.class_result(idx)
        f1_c = (2 * p_c * r_c / (p_c + r_c)) if (p_c + r_c) > 0 else 0.0
        per_class.append(
            {
                "class_id": int(cls_idx),
                "class_code": str(names.get(int(cls_idx), cls_idx)),
                "precision": round(float(p_c), 4),
                "recall": round(float(r_c), 4),
                "f1": round(float(f1_c), 4),
                "map50": round(float(ap50_c), 4),
                "map50_95": round(float(ap_c), 4),
            }
        )

    # Copy confusion matrix & training curves into assets/eval/ for UI & presentation
    eval_assets = PROJECT_ROOT / "assets" / "eval"
    eval_assets.mkdir(parents=True, exist_ok=True)
    eval_out_dir = Path(metrics.save_dir)
    for src_names, dst_name in (
        (("confusion_matrix.png",), "confusion_matrix.png"),
        (("confusion_matrix_normalized.png",), "confusion_matrix_normalized.png"),
        (("PR_curve.png", "BoxPR_curve.png"), "PR_curve.png"),
        (("F1_curve.png", "BoxF1_curve.png"), "F1_curve.png"),
    ):
        for fname in src_names:
            src = eval_out_dir / fname
            if src.exists():
                shutil.copy2(src, eval_assets / dst_name)
                break

    results_summary = {}
    results_csv = args.run_dir / "results.csv"
    epochs_completed = None
    if results_csv.exists():
        shutil.copy2(results_csv, eval_assets / "results.csv")
        df_res = pd.read_csv(results_csv)
        df_res.columns = [c.strip() for c in df_res.columns]
        epochs_completed = len(df_res)
        last = df_res.iloc[-1].to_dict()
        results_summary = {k: round(float(v), 5) for k, v in last.items() if isinstance(v, (int, float, np.number))}
        res_png = args.run_dir / "results.png"
        if res_png.exists():
            shutil.copy2(res_png, eval_assets / "results.png")

    dataset_stats_path = PROJECT_ROOT / "data" / "yolo_india" / "dataset_stats.json"
    dataset_stats = json.loads(dataset_stats_path.read_text(encoding="utf-8")) if dataset_stats_path.exists() else {}
    merge_stats_path = PROJECT_ROOT / "data" / "yolo_merged" / "merge_stats.json"
    merge_stats = json.loads(merge_stats_path.read_text(encoding="utf-8")) if merge_stats_path.exists() else {}

    detector = RoadDamageDetector(weights_path=args.weights)
    if args.val_images is not None:
        val_img_dir = args.val_images
    else:
        with args.data.open("r", encoding="utf-8") as f:
            data_yaml = yaml.safe_load(f) or {}
        base_rel = data_yaml.get("path", "../data/yolo_india")
        val_rel = data_yaml.get("val", "images/val")
        val_img_dir = (args.data.parent / base_rel / val_rel).resolve()

    calib = calibrate_scorer_k(
        detector,
        val_img_dir,
        PROJECT_ROOT / "config.yaml",
        sample_limit=args.calibrate_limit,
    )

    is_merged = "merged" in str(args.data).lower() and bool(merge_stats)
    model_meta = {
        "model_architecture": "YOLOv8n",
        "weights_file": "models/best.pt",
        "weights_size_mb": round(args.weights.stat().st_size / (1024**2), 2),
        "evaluated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "dataset": {
            "name": "RDD2022 India + Kaggle Annotated Potholes" if is_merged else "RDD2022 — India Subset",
            "license": "CC BY 4.0 (RDD2022) + CC0/Kaggle Pothole Detection",
            "doi": "https://doi.org/10.6084/m9.figshare.21431547.v1",
            "train_images": merge_stats.get("merged_train_total") if is_merged else dataset_stats.get("train_split_count"),
            "val_images": merge_stats.get("merged_val_total") if is_merged else dataset_stats.get("val_split_count"),
            "kept_target_class_counts": dataset_stats.get("kept_target_class_counts"),
            "merged_kaggle_pothole_boxes_d40": merge_stats.get("kaggle_voc_pothole_boxes_d40") if is_merged else None,
        },
        "training": {
            "epochs_completed": epochs_completed,
            "imgsz": 640,
            "device": args.device,
            "last_epoch_losses": results_summary,
        },
        "validation_metrics": {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4),
            "map50": round(map50, 4),
            "map50_95": round(map50_95, 4),
            "per_class": per_class,
        },
        "scoring_calibration": calib,
    }

    meta_out = PROJECT_ROOT / "models" / "model_config.yaml"
    with meta_out.open("w", encoding="utf-8") as f:
        yaml.safe_dump(model_meta, f, sort_keys=False)

    print("Saved evaluation metadata ->", meta_out)
    print(json.dumps(model_meta, indent=2))


if __name__ == "__main__":
    main()
