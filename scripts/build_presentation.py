"""Generate the ROADGUARD AI academic capstone presentation (PowerPoint .pptx)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


NAVY = RGBColor(15, 23, 42)        # #0F172A
SLATE = RGBColor(30, 41, 59)       # #1E293B
BLUE = RGBColor(37, 99, 235)       # #2563EB
SKY = RGBColor(56, 189, 248)       # #38BDF8
WHITE = RGBColor(248, 250, 252)    # #F8FAFC
LIGHT_BG = RGBColor(241, 245, 249) # #F1F5F9
DARK_TEXT = RGBColor(15, 23, 42)
MUTED_TEXT = RGBColor(71, 85, 105)
GREEN = RGBColor(22, 163, 74)
AMBER = RGBColor(217, 119, 6)
RED = RGBColor(220, 38, 38)
BORDER = RGBColor(203, 213, 225)


def _load_yaml(path: Path) -> dict:
    if path.exists():
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {}


def _load_json(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def _add_header(slide, title: str, subtitle: str, page_num: int) -> None:
    # Top navy bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.15))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    # Left blue accent stripe
    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.14), Inches(1.15))
    accent.fill.solid()
    accent.fill.fore_color.rgb = BLUE
    accent.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.45), Inches(0.14), Inches(11.6), Inches(0.95))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = title
    p1.font.size = Pt(24)
    p1.font.bold = True
    p1.font.color.rgb = WHITE

    p2 = tf.add_paragraph()
    p2.text = subtitle
    p2.font.size = Pt(12.5)
    p2.font.color.rgb = RGBColor(148, 163, 184)

    # Footer
    ft = slide.shapes.add_textbox(Inches(0.45), Inches(7.12), Inches(12.4), Inches(0.3))
    fp = ft.text_frame.paragraphs[0]
    fp.text = f"ROADGUARD AI  |  B.Tech IT Capstone Project (MAIT Delhi)  |  Slide {page_num}"
    fp.font.size = Pt(9.5)
    fp.font.color.rgb = MUTED_TEXT


def _add_card(slide, left: float, top: float, width: float, height: float, heading: str, bullets: list[str], *, fill_color=LIGHT_BG, accent_color=BLUE) -> None:
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.adjustments[0] = 0.03
    card.fill.solid()
    card.fill.fore_color.rgb = fill_color
    card.line.color.rgb = BORDER

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(0.07))
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent_color
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.2), Inches(top + 0.16), Inches(width - 0.4), Inches(height - 0.28))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = heading
    p0.font.size = Pt(15)
    p0.font.bold = True
    p0.font.color.rgb = DARK_TEXT
    p0.space_after = Pt(6)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"• {b}"
        p.font.size = Pt(12)
        p.font.color.rgb = MUTED_TEXT
        p.space_after = Pt(4)


def _add_table(slide, left: float, top: float, width: float, height: float, headers: list[str], rows: list[list[str]]) -> None:
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    table = shape.table
    for c_idx, h in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = SLATE
        p = cell.text_frame.paragraphs[0]
        p.text = h
        p.font.size = Pt(11.5)
        p.font.bold = True
        p.font.color.rgb = WHITE

    for r_idx, row in enumerate(rows, start=1):
        bg = WHITE if r_idx % 2 == 1 else LIGHT_BG
        for c_idx, val in enumerate(row):
            cell = table.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            p = cell.text_frame.paragraphs[0]
            p.text = str(val)
            p.font.size = Pt(11)
            p.font.color.rgb = DARK_TEXT


def _add_picture_safe(slide, img_path: Path, left: float, top: float, width: float, height: float, fallback_label: str) -> None:
    if img_path.exists():
        slide.shapes.add_picture(str(img_path), Inches(left), Inches(top), width=Inches(width), height=Inches(height))
    else:
        _add_card(slide, left, top, width, height, fallback_label, [f"Asset path: {img_path.relative_to(PROJECT_ROOT)}"])


def build_presentation(out_path: Path | None = None) -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    model_meta = _load_yaml(PROJECT_ROOT / "models" / "model_config.yaml")
    cfg = _load_yaml(PROJECT_ROOT / "config.yaml")
    ds_stats = _load_json(PROJECT_ROOT / "data" / "yolo_india" / "dataset_stats.json")

    val_metrics = model_meta.get("validation_metrics", {})
    calib = model_meta.get("scoring_calibration", {})
    training_meta = model_meta.get("training", {})

    # ------------------------------------------------------------------
    # Slide 1: Cover Slide
    # ------------------------------------------------------------------
    s1 = prs.slides.add_slide(blank_layout)
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()

    stripe = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.28), Inches(7.5))
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = BLUE
    stripe.line.fill.background()

    logo_path = PROJECT_ROOT / "assets" / "logo.png"
    if logo_path.exists():
        s1.shapes.add_picture(str(logo_path), Inches(0.85), Inches(0.95), width=Inches(1.1))

    tb = s1.shapes.add_textbox(Inches(0.85), Inches(2.25), Inches(11.6), Inches(3.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "ROADGUARD AI"
    p.font.size = Pt(46)
    p.font.bold = True
    p.font.color.rgb = WHITE

    p2 = tf.add_paragraph()
    p2.text = "AI-Powered Road Damage Detection & Infrastructure Monitoring System"
    p2.font.size = Pt(22)
    p2.font.color.rgb = SKY
    p2.space_after = Pt(18)

    p3 = tf.add_paragraph()
    p3.text = "B.Tech Information Technology (5th Semester) — Capstone Project"
    p3.font.size = Pt(15)
    p3.font.color.rgb = RGBColor(203, 213, 225)

    p4 = tf.add_paragraph()
    p4.text = "Maharaja Agrasen Institute of Technology (MAIT), Delhi  |  December 2026"
    p4.font.size = Pt(14)
    p4.font.color.rgb = RGBColor(148, 163, 184)

    # ------------------------------------------------------------------
    # Slide 2: Problem Statement & Motivation
    # ------------------------------------------------------------------
    s2 = prs.slides.add_slide(blank_layout)
    _add_header(s2, "Problem Statement & Motivation", "Why automated visual road surface screening matters", 2)
    _add_card(
        s2, 0.5, 1.45, 5.95, 5.3,
        "Manual Inspection Bottlenecks",
        [
            "Road defects (potholes, fatigue cracks, longitudinal & transverse cracks) increase accident risk and vehicle wear.",
            "Manual visual surveys are slow, subjective, labor-intensive, and hard to scale across municipal corridors.",
            "Inspection notes lack structured GPS history, standardized severity scoring, and audit-ready PDF reports.",
            "Maintenance prioritization becomes reactive instead of data-driven.",
        ],
        accent_color=RED,
    )
    _add_card(
        s2, 6.85, 1.45, 5.95, 5.3,
        "ROADGUARD AI Solution",
        [
            "Fine-tuned YOLOv8n object detector trained on RDD2022 India road imagery (4 damage classes).",
            "Explainable visual Condition Score (0–100) weighted by damage type & visible bounding-box area.",
            "EXIF GPS extraction with manual/preset fallback mapped onto interactive Folium GIS layers.",
            "SQLite inspection ledger powering live Plotly analytics and one-click ReportLab PDF reports.",
        ],
        accent_color=GREEN,
    )

    # ------------------------------------------------------------------
    # Slide 3: System Objectives & Scope Boundaries
    # ------------------------------------------------------------------
    s3 = prs.slides.add_slide(blank_layout)
    _add_header(s3, "Project Objectives & Scope Boundaries", "Delivering a complete engineering prototype with transparent limitations", 3)
    _add_card(
        s3, 0.5, 1.45, 6.1, 5.3,
        "Core Engineering Objectives",
        [
            "Detect & localize D00, D10, D20, and D40 damage from uploaded images and frame-sampled videos.",
            "Separate reusable core inference/scoring/DB/PDF Python modules from the Streamlit UI.",
            "Calibrate visual Condition Score constant K empirically on validation data.",
            "Persist inspections in relational SQLite tables with live dashboard filtering & deletion.",
            "Export branded PDF inspection reports for maintenance triage.",
        ],
        accent_color=BLUE,
    )
    _add_card(
        s3, 6.9, 1.45, 5.9, 5.3,
        "Explicit Academic Scope Disclaimer",
        [
            "Academic visual screening prototype — NOT a certified civil-engineering assessment system.",
            "Monocular 2D bounding boxes approximate visible surface distress area only.",
            "Cannot measure pothole depth, International Roughness Index (IRI), or subsurface structural integrity.",
            "EXIF GPS marks camera capture coordinates rather than sub-meter surveyed box coordinates.",
        ],
        accent_color=AMBER,
    )

    # ------------------------------------------------------------------
    # Slide 4: Technology Stack
    # ------------------------------------------------------------------
    s4 = prs.slides.add_slide(blank_layout)
    _add_header(s4, "Technology Stack", "Modular Python stack from deep learning training to interactive GIS & PDF export", 4)
    _add_table(
        s4, 0.5, 1.45, 12.3, 5.2,
        ["Layer", "Technology / Library", "Role in ROADGUARD AI"],
        [
            ["Deep Learning", "Ultralytics YOLOv8n, PyTorch (Apple MPS)", "4-class road damage object detection fine-tuned on RDD2022 India"],
            ["Computer Vision", "OpenCV (headless), Pillow", "Image validation, EXIF orientation decode, frame-strided MP4 processing"],
            ["Scoring Engine", "Custom Weighted Burden Model", "Burden B & calibrated Condition Score (0–100) + Good/Moderate/Poor tier"],
            ["Web Application", "Streamlit Multi-Page App (6 pages)", "Home, Dashboard, Detection, Condition Methodology, Damage Map, History"],
            ["GIS & Visualization", "Folium, streamlit-folium, Plotly", "Color-coded damage maps + interactive SQLite-driven analytics charts"],
            ["Database & Reports", "SQLite 3, ReportLab, Pytest", "Relational persistence, automated inspection PDFs, automated unit/integration tests"],
        ],
    )

    # ------------------------------------------------------------------
    # Slide 5: Dataset — RDD2022 India & Annotation Conversion
    # ------------------------------------------------------------------
    s5 = prs.slides.add_slide(blank_layout)
    _add_header(s5, "Dataset: RDD2022 India Subset & VOC-to-YOLO Pipeline", "Verified inventory, license attribution (CC BY 4.0), and class balance", 5)
    raw_counts = ds_stats.get("raw_annotation_class_counts", {})
    kept_counts = ds_stats.get("kept_target_class_counts", {})
    merge_stats = _load_json(PROJECT_ROOT / "data" / "yolo_merged" / "merge_stats.json")
    _add_card(
        s5, 0.5, 1.45, 5.95, 5.3,
        "Dataset Ingestion & Merge Pipeline",
        [
            "Primary: RDD2022 India (DOI 10.6084/m9.figshare.21431547.v1, CC BY 4.0): 7,706 raw images -> 2,965 train / 741 val.",
            f"Close-up Augmentation: Kaggle andrewmvd/pothole-detection ({merge_stats.get('kaggle_voc_pothole_boxes_d40', 1739)} D40 boxes) + {merge_stats.get('kaggle_clean_negative_images', 120)} clean pavement negatives.",
            f"Final Merged YOLO Split: {merge_stats.get('merged_train_total', 3593)} train / {merge_stats.get('merged_val_total', 898)} val images.",
            "Note: srajanchourasia/pothole-dataset was classification-only (no bboxes); only verified Pothole=0 negatives used.",
            "Important Imbalance: D10 (Transverse Crack) has only 68 raw RDD2022 India instances.",
        ],
        accent_color=BLUE,
    )
    _add_table(
        s5, 6.75, 1.45, 6.05, 5.3,
        ["Class ID", "Code", "Damage Type", "Weight", "Annotations Kept"],
        [
            ["0", "D00", "Longitudinal Crack", "1", str(kept_counts.get("D00", raw_counts.get("D00", 1555)))],
            ["1", "D10", "Transverse Crack", "2", str(kept_counts.get("D10", raw_counts.get("D10", 68)))],
            ["2", "D20", "Alligator Crack", "3", str(kept_counts.get("D20", raw_counts.get("D20", 2021)))],
            ["3", "D40", "Pothole", "4", f"{kept_counts.get('D40', 3187)} + {merge_stats.get('kaggle_voc_pothole_boxes_d40', 1739)}"],
        ],
    )

    # ------------------------------------------------------------------
    # Slide 6: System Architecture & Pipeline
    # ------------------------------------------------------------------
    s6 = prs.slides.add_slide(blank_layout)
    _add_header(s6, "System Architecture & Data Flow", "Strict separation between training pipeline, core engine, persistence, and UI", 6)
    _add_card(s6, 0.5, 1.45, 3.85, 2.5, "1. Input & Validation", ["Image (JPG/PNG/WEBP) & Video (MP4/AVI/MOV)", "core/preprocessing.py checks size & format", "core/gps_extractor.py parses EXIF GPS"], accent_color=BLUE)
    _add_card(s6, 4.7, 1.45, 3.85, 2.5, "2. Detection & Video Stride", ["core/detector.py loads models/best.pt", "core/video_processor.py samples every Nth frame", "Returns bounding boxes, classes, confidences"], accent_color=SKY)
    _add_card(s6, 8.9, 1.45, 3.9, 2.5, "3. Condition Scoring", ["core/condition_scorer.py computes Burden B", "Calibrated K maps B to 0–100 Condition Score", "Assigns Good / Moderate / Poor + priority"], accent_color=AMBER)
    _add_card(s6, 0.5, 4.25, 5.95, 2.55, "4. SQLite Relational Persistence", ["database/schema.sql: inspections + detections tables", "Stores geo-coordinates, annotated PNG path, PDF path", "Cascade delete & live SQL aggregations"], accent_color=GREEN)
    _add_card(s6, 6.85, 4.25, 5.95, 2.55, "5. Analytics, Mapping & Reports", ["1_Dashboard.py: live Plotly KPIs & trends", "4_Damage_Map.py: color-coded Folium markers", "core/report_generator.py: branded ReportLab PDFs"], accent_color=SLATE)

    # ------------------------------------------------------------------
    # Slide 7: Training Configuration (YOLOv8n on Apple MPS)
    # ------------------------------------------------------------------
    s7 = prs.slides.add_slide(blank_layout)
    _add_header(s7, "Model Training Configuration", "Fine-tuning Ultralytics YOLOv8n locally on Apple Silicon M4 (MPS)", 7)
    _add_table(
        s7, 0.5, 1.45, 6.1, 5.2,
        ["Hyperparameter", "Value Used"],
        [
            ["Base Model", "YOLOv8n (yolov8n.pt pretrained COCO)"],
            ["Dataset YAML", "training/road_damage.yaml (4 classes)"],
            ["Image Resolution (imgsz)", "640 x 640"],
            ["Epochs Completed", f"25 RDD2022 base + {training_meta.get('epochs_completed', 12)} merged fine-tune"],
            ["Batch Size & Optimizer", "Batch 16 | AdamW (lr0=0.0005 fine-tune)"],
            ["Compute Hardware", f"Apple Silicon M4 ({training_meta.get('device', 'mps')})"],
            ["Exported Weights", f"models/best.pt ({model_meta.get('weights_size_mb', 6.2)} MB)"],
        ],
    )
    _add_picture_safe(
        s7,
        PROJECT_ROOT / "assets" / "eval" / "results.png",
        6.9,
        1.45,
        5.9,
        5.2,
        "Training & Validation Curves (results.png)",
    )

    # ------------------------------------------------------------------
    # Slide 8: Real Model Evaluation Metrics
    # ------------------------------------------------------------------
    s8 = prs.slides.add_slide(blank_layout)
    val_img_count = model_meta.get("dataset", {}).get("val_images", 898)
    _add_header(s8, "Model Evaluation & Real Validation Metrics", f"Actual Ultralytics validation metrics recorded on {val_img_count} unseen validation images", 8)
    per_cls = val_metrics.get("per_class", [])
    rows_eval = [
        [
            "ALL CLASSES",
            f"{val_metrics.get('precision', 0):.4f}",
            f"{val_metrics.get('recall', 0):.4f}",
            f"{val_metrics.get('f1_score', 0):.4f}",
            f"{val_metrics.get('map50', 0):.4f}",
            f"{val_metrics.get('map50_95', 0):.4f}",
        ]
    ]
    for c in per_cls:
        rows_eval.append(
            [
                c.get("class_code", ""),
                f"{c.get('precision', 0):.4f}",
                f"{c.get('recall', 0):.4f}",
                f"{c.get('f1', 0):.4f}",
                f"{c.get('map50', 0):.4f}",
                f"{c.get('map50_95', 0):.4f}",
            ]
        )
    _add_table(
        s8, 0.5, 1.45, 6.2, 4.9,
        ["Class", "Precision", "Recall", "F1", "mAP@50", "mAP@50-95"],
        rows_eval,
    )
    _add_picture_safe(
        s8,
        PROJECT_ROOT / "assets" / "eval" / "confusion_matrix_normalized.png",
        6.95,
        1.45,
        5.85,
        5.2,
        "Normalized Confusion Matrix",
    )

    # ------------------------------------------------------------------
    # Slide 9: PR Curve & Error Analysis
    # ------------------------------------------------------------------
    s9 = prs.slides.add_slide(blank_layout)
    _add_header(s9, "Precision-Recall Curve & Class Imbalance Analysis", "Interpreting per-class behavior transparently", 9)
    _add_picture_safe(s9, PROJECT_ROOT / "assets" / "eval" / "PR_curve.png", 0.5, 1.45, 6.0, 5.2, "PR Curve")
    _add_picture_safe(s9, PROJECT_ROOT / "assets" / "eval" / "F1_curve.png", 6.8, 1.45, 6.0, 5.2, "F1 Confidence Curve")

    # ------------------------------------------------------------------
    # Slide 10: Road Condition Scoring & Calibration
    # ------------------------------------------------------------------
    s10 = prs.slides.add_slide(blank_layout)
    _add_header(s10, "Visual Road Condition Scoring & Calibration", "Weighted area burden formula calibrated empirically on validation detections", 10)
    _add_card(
        s10, 0.5, 1.45, 6.0, 5.3,
        "Mathematical Formulation",
        [
            "B = Sum(weight_i * bounding_box_area_i) / (image_area * frames_processed)",
            "Condition Score = 100 - min(100, K * B)",
            f"Calibrated K = {calib.get('calibrated_k', cfg.get('scoring', {}).get('calibration_k', 450.0))} across {calib.get('samples_evaluated', 300)} validation images.",
            f"Median positive burden B = {calib.get('median_burden_positive', 0):.5f}; 75th pct B = {calib.get('p75_burden_positive', 0):.5f}.",
            "Thresholds: Good >= 75 | Moderate 45–74.99 | Poor < 45.",
        ],
        accent_color=BLUE,
    )
    _add_table(
        s10, 6.8, 1.45, 6.0, 5.3,
        ["Class", "Weight", "Priority Mapping Rule"],
        [
            ["D00 Longitudinal Crack", "1", "Good (>= 75): Low — Routine Monitoring"],
            ["D10 Transverse Crack", "2", "Moderate (45–74.99): Medium — Scheduled Maintenance"],
            ["D20 Alligator Crack", "3", "Poor (< 45): High — Priority Inspection"],
            ["D40 Pothole", "4", "Highest visual severity multiplier due to safety hazard"],
        ],
    )

    # ------------------------------------------------------------------
    # Slide 11: Live Application UI — Home & Detection
    # ------------------------------------------------------------------
    s11 = prs.slides.add_slide(blank_layout)
    _add_header(s11, "Application Walkthrough — Home & Damage Detection", "Multi-page Streamlit interface with image & frame-sampled video workflows", 11)
    _add_picture_safe(s11, PROJECT_ROOT / "docs" / "screenshots" / "01_home.png", 0.5, 1.45, 6.0, 4.9, "Home Page Screenshot")
    _add_picture_safe(s11, PROJECT_ROOT / "docs" / "screenshots" / "02_detection.png", 6.8, 1.45, 6.0, 4.9, "Detection Page Screenshot")

    # ------------------------------------------------------------------
    # Slide 12: Live Application UI — Analytics Dashboard & GIS Map
    # ------------------------------------------------------------------
    s12 = prs.slides.add_slide(blank_layout)
    _add_header(s12, "Application Walkthrough — Analytics & Folium GIS Map", "Live database-driven Plotly charts and color-coded geospatial markers", 12)
    _add_picture_safe(s12, PROJECT_ROOT / "docs" / "screenshots" / "03_dashboard.png", 0.5, 1.45, 6.0, 4.9, "Analytics Dashboard Screenshot")
    _add_picture_safe(s12, PROJECT_ROOT / "docs" / "screenshots" / "04_damage_map.png", 6.8, 1.45, 6.0, 4.9, "Damage Map Screenshot")

    # ------------------------------------------------------------------
    # Slide 13: Condition Methodology & Automated PDF Reporting
    # ------------------------------------------------------------------
    s13 = prs.slides.add_slide(blank_layout)
    _add_header(s13, "Condition Explorer, Inspection History & PDF Reports", "Audit-ready ReportLab PDF generation and relational history management", 13)
    _add_picture_safe(s13, PROJECT_ROOT / "docs" / "screenshots" / "05_condition_assessment.png", 0.5, 1.45, 6.0, 4.9, "Condition Assessment Screenshot")
    _add_picture_safe(s13, PROJECT_ROOT / "docs" / "screenshots" / "06_reports_history.png", 6.8, 1.45, 6.0, 4.9, "Reports & History Screenshot")

    # ------------------------------------------------------------------
    # Slide 14: Engineering Quality, Testing & Limitations
    # ------------------------------------------------------------------
    s14 = prs.slides.add_slide(blank_layout)
    _add_header(s14, "Software Engineering Quality, Testing & Limitations", "Automated verification with Pytest and honest system constraints", 14)
    _add_card(
        s14, 0.5, 1.45, 5.95, 5.3,
        "Verification & Code Quality",
        [
            "Pytest suite covering database CRUD, condition scorer, EXIF GPS, preprocessing, PDF output, video frame sampling, and live weights.",
            "Missing weights, unreadable uploads, empty detections, and missing EXIF tags are handled gracefully without crashes.",
            "Reusable architecture cleanly decouples core/, database/, training/, utils/, and pages/.",
        ],
        accent_color=GREEN,
    )
    _add_card(
        s14, 6.85, 1.45, 5.95, 5.3,
        "Known Limitations",
        [
            "D10 class under-representation in RDD2022 India (68 labels) lowers D10 recall relative to D40/D20.",
            "Dashcam video EXIF telemetry streams (NMEA/GPX) are not parsed yet; video GPS uses manual/preset coordinates.",
            "Visual Condition Score is a screening proxy, not an IRI or Falling Weight Deflectometer measurement.",
        ],
        accent_color=AMBER,
    )

    # ------------------------------------------------------------------
    # Slide 15: Future Scope & Conclusion
    # ------------------------------------------------------------------
    s15 = prs.slides.add_slide(blank_layout)
    _add_header(s15, "Future Enhancements & Conclusion", "Scaling ROADGUARD AI beyond the academic capstone prototype", 15)
    _add_card(
        s15, 0.5, 1.45, 5.95, 5.3,
        "Future Scope",
        [
            "Multi-country RDD2022 fine-tuning and targeted oversampling / augmentation for D10 Transverse Cracks.",
            "Deduplicated multi-frame object tracking (ByteTrack / BoT-SORT) for long highway video surveys.",
            "GPX/NMEA dashcam telemetry sync and depth camera / LiDAR severity fusion.",
            "Cloud deployment on Hugging Face Spaces with PostgreSQL/PostGIS backend.",
        ],
        accent_color=SKY,
    )
    _add_card(
        s15, 6.85, 1.45, 5.95, 5.3,
        "Conclusion",
        [
            "Delivered a working end-to-end road inspection system trained locally on RDD2022 India.",
            "Combines deep learning object detection, calibrated visual condition scoring, EXIF/GIS mapping, live analytics, and PDF export.",
            "Bridges raw computer vision predictions with actionable municipal screening workflows.",
        ],
        accent_color=BLUE,
    )

    destination = out_path or (PROJECT_ROOT / "docs" / "ROADGUARD_AI_Presentation.pptx")
    destination.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(destination))
    print(f"Saved presentation -> {destination}")
    return destination


if __name__ == "__main__":
    build_presentation()
