"""FastAPI backend exposing ROADGUARD AI detection, scoring, SQLite, GIS, and PDF reports."""

from __future__ import annotations

import base64
from contextlib import asynccontextmanager
import csv
import io
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

from core.condition_scorer import RoadConditionScorer
from core.detector import RoadDamageDetector
from core.gps_extractor import extract_gps_from_bytes, validate_coordinates
from core.preprocessing import decode_image_bytes, validate_upload_file
from core.report_generator import generate_inspection_pdf
from core.video_processor import process_video_bytes
from database.db import get_connection, init_db
from database.operations import (
    create_inspection,
    delete_inspection,
    get_analytics_summary,
    get_inspection,
    list_geotagged_inspections,
    list_inspections,
    update_report_path,
)
from utils.helpers import generate_inspection_code, load_config, resolve_project_path
from utils.image_utils import encode_image_png_bytes, save_image_bgr
from utils.metrics import load_model_metadata

_DETECTOR: RoadDamageDetector | None = None


def get_detector() -> RoadDamageDetector:
    """Return a cached singleton RoadDamageDetector loaded from models/best.pt."""
    global _DETECTOR
    if _DETECTOR is None:
        _DETECTOR = RoadDamageDetector()
    return _DETECTOR


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    get_detector()
    yield


app = FastAPI(
    title="ROADGUARD AI API",
    description="REST API wrapping YOLOv8n road damage detection, visual condition scoring, SQLite ledger, and ReportLab PDF export.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _strip_internal_fields(det: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-serializable copy of a detection dictionary."""
    return {
        "frame_index": int(det.get("frame_index", 0)),
        "class_id": int(det.get("class_id", 0)),
        "class_code": str(det.get("class_code", "")),
        "class_name": str(det.get("class_name", "")),
        "confidence": float(det.get("confidence", 0.0)),
        "x1": float(det.get("x1", 0.0)),
        "y1": float(det.get("y1", 0.0)),
        "x2": float(det.get("x2", 0.0)),
        "y2": float(det.get("y2", 0.0)),
        "box_area": float(det.get("box_area", 0.0)),
        "weight": float(det.get("weight", 1.0)),
        "color": str(det.get("color", "#3B82F6")),
    }


def _per_inspection_class_counts() -> dict[int, dict[str, int]]:
    """Aggregate detection class counts per inspection_id from SQLite."""
    counts: dict[int, dict[str, int]] = {}
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT inspection_id, class_code, COUNT(*) AS cnt
            FROM detections
            GROUP BY inspection_id, class_code
            """
        ).fetchall()
    for row in rows:
        iid = int(row["inspection_id"])
        counts.setdefault(iid, {"D00": 0, "D10": 0, "D20": 0, "D40": 0})
        counts[iid][str(row["class_code"])] = int(row["cnt"])
    return counts


def _decorate_inspection(row: dict[str, Any], class_counts: dict[int, dict[str, int]] | None = None) -> dict[str, Any]:
    """Attach computed API URLs and per-class counts to an inspection dict."""
    rec = dict(row)
    iid = int(rec["id"])
    annot_rel = rec.get("annotated_image_path")
    has_annot = bool(annot_rel and resolve_project_path(annot_rel).exists())
    rec["annotated_image_url"] = f"/api/inspections/{iid}/image" if has_annot else None
    rec["report_pdf_url"] = f"/api/reports/{iid}/pdf"
    code = str(rec.get("inspection_code", ""))
    vid_rel = f"reports/generated/{code}_annotated.mp4"
    rec["annotated_video_url"] = f"/api/inspections/{iid}/video" if resolve_project_path(vid_rel).exists() else None
    if class_counts is not None:
        rec["class_counts"] = class_counts.get(iid, {"D00": 0, "D10": 0, "D20": 0, "D40": 0})
    return rec


@app.get("/api/health")
def health() -> dict[str, Any]:
    detector = get_detector()
    summary = get_analytics_summary()
    return {
        "status": "ok",
        "detector_ready": detector.is_ready(),
        "weights_path": str(detector.weights_path),
        "total_inspections": summary["total_inspections"],
    }


@app.get("/api/dashboard")
def get_dashboard() -> dict[str, Any]:
    cfg = load_config()
    detector = get_detector()
    summary = get_analytics_summary()
    model_meta = load_model_metadata()
    recent_rows = list_inspections(limit=50)
    per_insp_counts = _per_inspection_class_counts()

    val_metrics = model_meta.get("validation_metrics", {})
    scoring_calib = model_meta.get("scoring_calibration", {})
    classes_cfg = cfg.get("model", {}).get("classes", {})

    # Normalize class distribution so all 4 RDD2022 classes appear consistently
    existing_dist = {item["class_code"]: item for item in summary["class_distribution"]}
    full_class_dist = []
    for _, info in classes_cfg.items():
        code = str(info["code"])
        entry = existing_dist.get(code)
        full_class_dist.append(
            {
                "class_code": code,
                "class_name": str(info["name"]),
                "weight": float(info.get("weight", 1.0)),
                "color": str(info.get("color", "#3B82F6")),
                "count": int(entry["count"]) if entry else 0,
                "avg_confidence": round(float(entry["avg_confidence"]), 3) if entry and entry["avg_confidence"] is not None else 0.0,
            }
        )

    trend_enriched = []
    for t in summary["trend"]:
        iid = int(t["id"])
        trend_enriched.append(
            {
                **t,
                "class_counts": per_insp_counts.get(iid, {"D00": 0, "D10": 0, "D20": 0, "D40": 0}),
            }
        )

    return {
        "app": {
            "name": cfg.get("app", {}).get("name", "ROADGUARD AI"),
            "subtitle": cfg.get("app", {}).get("subtitle", "Automated Road Surface Screening & Infrastructure Monitoring"),
            "disclaimer": cfg.get("app", {}).get("disclaimer", ""),
        },
        "kpis": {
            "total_inspections": summary["total_inspections"],
            "total_detections": summary["total_detections"],
            "avg_condition_score": summary["avg_condition_score"],
            "geotagged_count": summary["geotagged_count"],
            "condition_counts": summary["condition_counts"],
            "engine_ready": detector.is_ready(),
            "engine_status": "Active (best.pt)" if detector.is_ready() else "Weights Missing",
            "load_error": detector.load_error,
            "map50": float(val_metrics.get("map50", 0.0)),
            "map50_95": float(val_metrics.get("map50_95", 0.0)),
            "precision": float(val_metrics.get("precision", 0.0)),
            "recall": float(val_metrics.get("recall", 0.0)),
            "f1_score": float(val_metrics.get("f1_score", 0.0)),
        },
        "model": {
            "architecture": model_meta.get("model_architecture", "YOLOv8n"),
            "weights_file": model_meta.get("weights_file", "models/best.pt"),
            "weights_size_mb": model_meta.get("weights_size_mb"),
            "evaluated_at": model_meta.get("evaluated_at"),
            "dataset": model_meta.get("dataset", {}),
            "per_class": val_metrics.get("per_class", []),
            "default_conf": float(cfg.get("model", {}).get("conf_threshold", 0.25)),
            "default_iou": float(cfg.get("model", {}).get("iou_threshold", 0.45)),
        },
        "scoring": {
            "calibration_k": float(cfg.get("scoring", {}).get("calibration_k", 101.0)),
            "calibrated": bool(cfg.get("scoring", {}).get("calibrated", False)),
            "thresholds": cfg.get("scoring", {}).get("thresholds", {"good_min": 75.0, "moderate_min": 45.0}),
            "calibration_stats": scoring_calib,
        },
        "class_distribution": full_class_dist,
        "trend": trend_enriched,
        "recent_inspections": [_decorate_inspection(r, per_insp_counts) for r in recent_rows],
        "gps": cfg.get("gps", {}),
    }


@app.post("/api/detect")
async def detect_road_damage(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    frame_interval: int = Form(15),
    max_frames: int = Form(60),
    gps_mode: str = Form("auto"),
    latitude: float | None = Form(None),
    longitude: float | None = Form(None),
    location_label: str | None = Form(None),
    notes: str | None = Form(None),
    save_to_db: bool = Form(True),
) -> dict[str, Any]:
    cfg = load_config()
    detector = get_detector()
    if not detector.is_ready():
        raise HTTPException(status_code=503, detail=detector.load_error or "Model weights are not loaded.")

    filename = file.filename or "upload.jpg"
    raw_bytes = await file.read()
    ext = Path(filename).suffix.lower().lstrip(".")
    img_exts = {e.lower() for e in cfg.get("upload", {}).get("allowed_image_extensions", [])}
    vid_exts = {e.lower() for e in cfg.get("upload", {}).get("allowed_video_extensions", [])}

    if ext in img_exts:
        kind = "image"
    elif ext in vid_exts:
        kind = "video"
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '.{ext}'. Allowed images: {sorted(img_exts)}; videos: {sorted(vid_exts)}.",
        )

    ok_valid, valid_msg = validate_upload_file(filename, len(raw_bytes), kind=kind, config=cfg)
    if not ok_valid:
        raise HTTPException(status_code=400, detail=valid_msg)

    scorer = RoadConditionScorer(cfg)
    inspection_code = generate_inspection_code()

    lat_val: float | None = None
    lon_val: float | None = None
    gps_source = "none"
    loc_lbl = location_label.strip() if location_label else None
    exif_info: dict[str, Any] = {"found": False, "message": "Not inspected for video."}

    if kind == "image":
        try:
            bgr, width, height = decode_image_bytes(raw_bytes)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        exif_info = extract_gps_from_bytes(raw_bytes)
        mode = gps_mode.lower().strip()
        if mode in ("auto", "exif") and exif_info["found"]:
            lat_val = float(exif_info["latitude"])
            lon_val = float(exif_info["longitude"])
            gps_source = "exif"
            loc_lbl = loc_lbl or "EXIF Image Location"
        elif mode in ("preset", "manual", "auto") and latitude is not None and longitude is not None:
            ok_c, msg_c = validate_coordinates(latitude, longitude)
            if not ok_c:
                raise HTTPException(status_code=400, detail=msg_c)
            lat_val = float(latitude)
            lon_val = float(longitude)
            gps_source = "preset" if mode == "preset" else "manual"
            loc_lbl = loc_lbl or "Field Inspection Site"

        det_res = detector.predict_image(bgr, conf=conf, iou=iou)
        assessment = scorer.assess(det_res.detections, width, height, frames_processed=1)
        clean_dets = [_strip_internal_fields(d) for d in det_res.detections]

        annot_png_bytes = encode_image_png_bytes(det_res.annotated_bgr)
        annot_b64 = base64.b64encode(annot_png_bytes).decode("ascii")

        annotated_rel: str | None = None
        inspection_id: int | None = None
        record: dict[str, Any] | None = None
        pdf_url: str | None = None

        if save_to_db:
            annotated_rel = f"reports/generated/{inspection_code}_annotated.png"
            save_image_bgr(det_res.annotated_bgr, resolve_project_path(annotated_rel))
            inspection_id, inspection_code = create_inspection(
                source_type="image",
                source_filename=filename,
                image_width=width,
                image_height=height,
                frames_processed=1,
                detections=det_res.detections,
                damage_burden=assessment.damage_burden,
                condition_score=assessment.condition_score,
                condition_label=assessment.condition_label,
                priority_level=assessment.priority_level,
                latitude=lat_val,
                longitude=lon_val,
                gps_source=gps_source,
                location_label=loc_lbl,
                annotated_image_path=annotated_rel,
                model_weights=det_res.model_weights,
                notes=notes.strip() if notes else None,
                inspection_code=inspection_code,
            )
            record = get_inspection(inspection_id)
            if record:
                pdf_path = generate_inspection_pdf(record)
                rel_pdf = f"reports/generated/{Path(pdf_path).name}"
                update_report_path(inspection_id, rel_pdf)
                record = get_inspection(inspection_id)
                pdf_url = f"/api/reports/{inspection_id}/pdf"

        return {
            "inspection_id": inspection_id,
            "inspection_code": inspection_code,
            "source_type": "image",
            "source_filename": filename,
            "image_width": width,
            "image_height": height,
            "frames_processed": 1,
            "inference_ms": det_res.inference_ms,
            "detections": clean_dets,
            "assessment": {
                "damage_burden": assessment.damage_burden,
                "condition_score": assessment.condition_score,
                "condition_label": assessment.condition_label,
                "priority_level": assessment.priority_level,
                "calibration_k": assessment.calibration_k,
                "total_detections": assessment.total_detections,
                "class_summary": assessment.class_summary,
                "formula_explanation": assessment.formula_explanation,
                "disclaimer": assessment.disclaimer,
            },
            "gps": {
                "found": lat_val is not None and lon_val is not None,
                "latitude": lat_val,
                "longitude": lon_val,
                "gps_source": gps_source,
                "location_label": loc_lbl,
                "exif_message": exif_info["message"],
            },
            "annotated_image_data_url": f"data:image/png;base64,{annot_b64}",
            "annotated_image_url": f"/api/inspections/{inspection_id}/image" if inspection_id else None,
            "annotated_video_url": None,
            "keyframes": [],
            "report_pdf_url": pdf_url,
            "warnings": det_res.warnings,
            "record": _decorate_inspection(record) if record else None,
        }

    # Video inference path
    mode = gps_mode.lower().strip()
    if mode in ("preset", "manual", "auto") and latitude is not None and longitude is not None:
        ok_c, msg_c = validate_coordinates(latitude, longitude)
        if not ok_c:
            raise HTTPException(status_code=400, detail=msg_c)
        lat_val = float(latitude)
        lon_val = float(longitude)
        gps_source = "preset" if mode == "preset" else "manual"
        loc_lbl = loc_lbl or "Video Survey Corridor"

    annot_vid_abs = resolve_project_path(f"reports/generated/{inspection_code}_annotated.mp4") if save_to_db else None
    try:
        vid_res = process_video_bytes(
            raw_bytes,
            filename,
            detector,
            frame_interval=frame_interval,
            max_frames=max_frames,
            conf=conf,
            iou=iou,
            export_annotated_video=save_to_db,
            annotated_output_path=annot_vid_abs,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    assessment = scorer.assess(
        vid_res.detections,
        vid_res.frame_width,
        vid_res.frame_height,
        frames_processed=vid_res.frames_processed,
    )
    clean_dets = [_strip_internal_fields(d) for d in vid_res.detections]

    rep_b64: str | None = None
    rep_rel: str | None = None
    if vid_res.representative_bgr is not None:
        rep_png = encode_image_png_bytes(vid_res.representative_bgr)
        rep_b64 = base64.b64encode(rep_png).decode("ascii")
        if save_to_db:
            rep_rel = f"reports/generated/{inspection_code}_keyframe.png"
            save_image_bgr(vid_res.representative_bgr, resolve_project_path(rep_rel))

    keyframes_payload = []
    for fnum, kf_bgr, cnt in vid_res.keyframes[:6]:
        kf_b64 = base64.b64encode(encode_image_png_bytes(kf_bgr)).decode("ascii")
        keyframes_payload.append(
            {
                "frame_index": int(fnum),
                "detections": int(cnt),
                "image_data_url": f"data:image/png;base64,{kf_b64}",
            }
        )

    inspection_id = None
    record = None
    pdf_url = None
    if save_to_db:
        inspection_id, inspection_code = create_inspection(
            source_type="video",
            source_filename=filename,
            image_width=vid_res.frame_width,
            image_height=vid_res.frame_height,
            frames_processed=vid_res.frames_processed,
            detections=vid_res.detections,
            damage_burden=assessment.damage_burden,
            condition_score=assessment.condition_score,
            condition_label=assessment.condition_label,
            priority_level=assessment.priority_level,
            latitude=lat_val,
            longitude=lon_val,
            gps_source=gps_source,
            location_label=loc_lbl,
            annotated_image_path=rep_rel,
            model_weights=str(detector.weights_path),
            notes=notes.strip() if notes else None,
            inspection_code=inspection_code,
        )
        record = get_inspection(inspection_id)
        if record:
            pdf_path = generate_inspection_pdf(record)
            rel_pdf = f"reports/generated/{Path(pdf_path).name}"
            update_report_path(inspection_id, rel_pdf)
            record = get_inspection(inspection_id)
            pdf_url = f"/api/reports/{inspection_id}/pdf"

    return {
        "inspection_id": inspection_id,
        "inspection_code": inspection_code,
        "source_type": "video",
        "source_filename": filename,
        "image_width": vid_res.frame_width,
        "image_height": vid_res.frame_height,
        "frames_processed": vid_res.frames_processed,
        "total_video_frames": vid_res.total_video_frames,
        "fps": vid_res.fps,
        "inference_ms": vid_res.total_inference_ms,
        "detections": clean_dets,
        "assessment": {
            "damage_burden": assessment.damage_burden,
            "condition_score": assessment.condition_score,
            "condition_label": assessment.condition_label,
            "priority_level": assessment.priority_level,
            "calibration_k": assessment.calibration_k,
            "total_detections": assessment.total_detections,
            "class_summary": assessment.class_summary,
            "formula_explanation": assessment.formula_explanation,
            "disclaimer": assessment.disclaimer,
        },
        "gps": {
            "found": lat_val is not None and lon_val is not None,
            "latitude": lat_val,
            "longitude": lon_val,
            "gps_source": gps_source,
            "location_label": loc_lbl,
            "exif_message": exif_info["message"],
        },
        "annotated_image_data_url": f"data:image/png;base64,{rep_b64}" if rep_b64 else None,
        "annotated_image_url": f"/api/inspections/{inspection_id}/image" if inspection_id and rep_rel else None,
        "annotated_video_url": (
            f"/api/inspections/{inspection_id}/video"
            if inspection_id and vid_res.annotated_video_path and Path(vid_res.annotated_video_path).exists()
            else None
        ),
        "keyframes": keyframes_payload,
        "report_pdf_url": pdf_url,
        "warnings": [],
        "record": _decorate_inspection(record) if record else None,
    }


@app.get("/api/inspections")
def api_list_inspections(
    condition: str | None = Query(default="All"),
    source_type: str | None = Query(default="All"),
    search: str | None = Query(default=None),
    geotagged_only: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=500),
) -> dict[str, Any]:
    rows = (
        list_geotagged_inspections()
        if geotagged_only
        else list_inspections(condition_filter=condition, source_filter=source_type, limit=limit)
    )
    if geotagged_only:
        if condition and condition != "All":
            rows = [r for r in rows if r["condition_label"] == condition]
        if source_type and source_type != "All":
            rows = [r for r in rows if r["source_type"] == source_type]

    if search and search.strip():
        needle = search.strip().lower()
        rows = [
            r
            for r in rows
            if needle in str(r.get("inspection_code", "")).lower()
            or needle in str(r.get("source_filename", "")).lower()
            or needle in str(r.get("location_label", "") or "").lower()
            or needle in str(r.get("condition_label", "")).lower()
        ]

    per_insp_counts = _per_inspection_class_counts()
    decorated = [_decorate_inspection(r, per_insp_counts) for r in rows]
    geotagged = [r for r in decorated if r.get("latitude") is not None and r.get("longitude") is not None]
    summary = get_analytics_summary()

    return {
        "total": len(decorated),
        "summary": summary,
        "inspections": decorated,
        "geotagged": geotagged,
    }


@app.get("/api/inspections/{inspection_id}")
def api_get_inspection(inspection_id: int) -> dict[str, Any]:
    rec = get_inspection(inspection_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Inspection {inspection_id} not found.")

    cfg = load_config()
    scorer = RoadConditionScorer(cfg)
    assessment = scorer.assess(
        rec["detections"],
        rec["image_width"],
        rec["image_height"],
        frames_processed=rec["frames_processed"],
    )
    per_insp_counts = _per_inspection_class_counts()
    out = _decorate_inspection(rec, per_insp_counts)
    out["assessment"] = {
        "damage_burden": assessment.damage_burden,
        "condition_score": assessment.condition_score,
        "condition_label": assessment.condition_label,
        "priority_level": assessment.priority_level,
        "calibration_k": assessment.calibration_k,
        "class_summary": assessment.class_summary,
        "formula_explanation": assessment.formula_explanation,
    }
    return out


@app.delete("/api/inspections/{inspection_id}")
def api_delete_inspection(inspection_id: int) -> dict[str, Any]:
    rec = get_inspection(inspection_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Inspection {inspection_id} not found.")

    code = str(rec.get("inspection_code", ""))
    for key in ("annotated_image_path", "report_pdf_path"):
        rel = rec.get(key)
        if rel:
            resolve_project_path(rel).unlink(missing_ok=True)
    if code:
        resolve_project_path(f"reports/generated/{code}_annotated.mp4").unlink(missing_ok=True)

    deleted = delete_inspection(inspection_id)
    return {"deleted": deleted, "inspection_id": inspection_id, "inspection_code": code}


@app.get("/api/inspections/{inspection_id}/image")
def api_get_annotated_image(inspection_id: int) -> FileResponse:
    rec = get_inspection(inspection_id)
    if not rec or not rec.get("annotated_image_path"):
        raise HTTPException(status_code=404, detail="Annotated image not found.")
    img_abs = resolve_project_path(rec["annotated_image_path"])
    if not img_abs.exists():
        raise HTTPException(status_code=404, detail="Annotated image file missing on disk.")
    return FileResponse(path=img_abs, media_type="image/png", filename=img_abs.name)


@app.get("/api/inspections/{inspection_id}/video")
def api_get_annotated_video(inspection_id: int) -> FileResponse:
    rec = get_inspection(inspection_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    code = str(rec.get("inspection_code", ""))
    vid_abs = resolve_project_path(f"reports/generated/{code}_annotated.mp4")
    if not vid_abs.exists():
        raise HTTPException(status_code=404, detail="Annotated video not found.")
    return FileResponse(path=vid_abs, media_type="video/mp4", filename=vid_abs.name)


@app.get("/api/reports/{inspection_id}/pdf")
def api_download_pdf_report(inspection_id: int) -> FileResponse:
    rec = get_inspection(inspection_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Inspection {inspection_id} not found.")

    pdf_rel = rec.get("report_pdf_path")
    pdf_abs = resolve_project_path(pdf_rel) if pdf_rel else None
    if pdf_abs is None or not pdf_abs.exists():
        generated = generate_inspection_pdf(rec)
        rel = f"reports/generated/{Path(generated).name}"
        update_report_path(inspection_id, rel)
        pdf_abs = generated

    return FileResponse(
        path=pdf_abs,
        media_type="application/pdf",
        filename=f"{rec['inspection_code']}.pdf",
    )


@app.get("/api/reports/export/csv")
def api_export_csv() -> StreamingResponse:
    rows = list_inspections(limit=500)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "inspection_code",
            "created_at",
            "source_type",
            "source_filename",
            "frames_processed",
            "total_detections",
            "damage_burden",
            "condition_score",
            "condition_label",
            "priority_level",
            "latitude",
            "longitude",
            "gps_source",
            "location_label",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.get("id"),
                r.get("inspection_code"),
                r.get("created_at"),
                r.get("source_type"),
                r.get("source_filename"),
                r.get("frames_processed"),
                r.get("total_detections"),
                r.get("damage_burden"),
                r.get("condition_score"),
                r.get("condition_label"),
                r.get("priority_level"),
                r.get("latitude"),
                r.get("longitude"),
                r.get("gps_source"),
                r.get("location_label"),
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="roadguard-inspections.csv"'},
    )
