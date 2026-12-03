"""Road Damage Detection page supporting Image and Video inference."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import streamlit as st

from core.condition_scorer import RoadConditionScorer
from core.detector import RoadDamageDetector
from core.gps_extractor import extract_gps_from_bytes, validate_coordinates
from core.preprocessing import decode_image_bytes, validate_upload_file
from core.report_generator import generate_inspection_pdf
from core.video_processor import process_video_bytes
from database.db import init_db
from database.operations import create_inspection, get_inspection, update_report_path
from utils.helpers import generate_inspection_code, load_config, resolve_project_path
from utils.image_utils import bgr_to_rgb, encode_image_png_bytes, save_image_bgr
from utils.ui_theme import (
    apply_page_theme,
    condition_badge_html,
    render_hero,
    render_sidebar_status,
)

apply_page_theme("Road Damage Detection", page_icon="🔍")
init_db()
render_sidebar_status()

cfg = load_config()
render_hero(
    "Road Damage Detection Engine",
    "Run fine-tuned YOLOv8n detection on road images or videos, compute condition scores, attach GPS tags, and export PDF reports.",
)


@st.cache_resource
def get_detector() -> RoadDamageDetector:
    return RoadDamageDetector()


detector = get_detector()
scorer = RoadConditionScorer(cfg)

if not detector.is_ready():
    st.error(detector.load_error)
    st.info(
        "To train the model locally on Apple Silicon MPS, run:\n"
        "1. `.venv/bin/python training/prepare_rdd2022.py`\n"
        "2. `.venv/bin/python training/train.py`"
    )
    st.stop()

with st.sidebar:
    st.markdown("### Inference Controls")
    conf_thresh = st.slider(
        "Confidence Threshold",
        min_value=0.10,
        max_value=0.90,
        value=float(cfg["model"].get("conf_threshold", 0.25)),
        step=0.05,
    )
    iou_thresh = st.slider(
        "NMS IoU Threshold",
        min_value=0.20,
        max_value=0.80,
        value=float(cfg["model"].get("iou_threshold", 0.45)),
        step=0.05,
    )
    save_to_db = st.checkbox("Save inspection to SQLite history", value=True)

tab_img, tab_vid = st.tabs(["Image Detection", "Video Detection"])

# ---------------------------------------------------------------------------
# IMAGE DETECTION TAB
# ---------------------------------------------------------------------------
with tab_img:
    uploaded_img = st.file_uploader(
        "Upload a road surface image",
        type=cfg["upload"]["allowed_image_extensions"],
        key="img_uploader",
    )

    if uploaded_img is not None:
        raw_bytes = uploaded_img.getvalue()
        ok_valid, valid_msg = validate_upload_file(
            uploaded_img.name,
            len(raw_bytes),
            kind="image",
            config=cfg,
        )
        if not ok_valid:
            st.error(valid_msg)
        else:
            exif_gps = extract_gps_from_bytes(raw_bytes)
            st.markdown("#### Location / GPS Tagging")
            gps_mode_options = (
                ["Use EXIF GPS", "Select Preset Location", "Manual Coordinates", "No GPS"]
                if exif_gps["found"]
                else ["Select Preset Location", "Manual Coordinates", "No GPS"]
            )
            gps_mode = st.radio(
                "Coordinate source",
                gps_mode_options,
                horizontal=True,
                key="img_gps_mode",
                help="EXIF GPS reflects the camera capture location when embedded in the image.",
            )

            lat_val: float | None = None
            lon_val: float | None = None
            gps_source = "none"
            loc_label: str | None = None

            if gps_mode == "Use EXIF GPS" and exif_gps["found"]:
                lat_val = exif_gps["latitude"]
                lon_val = exif_gps["longitude"]
                gps_source = "exif"
                loc_label = "EXIF Image Location"
                st.success(exif_gps["message"])
            elif gps_mode == "Select Preset Location":
                presets = cfg.get("gps", {}).get("presets", {})
                chosen = st.selectbox("Preset road location", list(presets.keys()), key="img_preset")
                lat_val, lon_val = [float(x) for x in presets[chosen]]
                gps_source = "preset"
                loc_label = chosen
            elif gps_mode == "Manual Coordinates":
                g1, g2, g3 = st.columns(3)
                default_center = cfg.get("gps", {}).get("default_center", {})
                lat_val = g1.number_input("Latitude", value=float(default_center.get("lat", 28.7041)), format="%.6f", key="img_lat")
                lon_val = g2.number_input("Longitude", value=float(default_center.get("lon", 77.1025)), format="%.6f", key="img_lon")
                loc_label = g3.text_input("Location label", value="Field Inspection Site", key="img_loc_lbl")
                gps_source = "manual"

            if not exif_gps["found"]:
                st.caption(f"EXIF status: {exif_gps['message']}")

            notes = st.text_input("Inspection notes (optional)", value="", key="img_notes")

            if st.button("Run Road Damage Detection", type="primary", key="run_img_btn"):
                if gps_source in ("manual", "preset"):
                    ok_coords, coord_msg = validate_coordinates(lat_val, lon_val)
                    if not ok_coords:
                        st.error(coord_msg)
                        st.stop()

                with st.spinner("Running YOLOv8n inference and visual condition scoring..."):
                    bgr, width, height = decode_image_bytes(raw_bytes)
                    det_res = detector.predict_image(bgr, conf=conf_thresh, iou=iou_thresh)
                    assessment = scorer.assess(det_res.detections, width, height, frames_processed=1)

                    annotated_rel_path: str | None = None
                    inspection_id: int | None = None
                    inspection_code = generate_inspection_code()

                    if save_to_db:
                        img_out_path = resolve_project_path(f"reports/generated/{inspection_code}_annotated.png")
                        save_image_bgr(det_res.annotated_bgr, img_out_path)
                        annotated_rel_path = f"reports/generated/{inspection_code}_annotated.png"

                        inspection_id, inspection_code = create_inspection(
                            source_type="image",
                            source_filename=uploaded_img.name,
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
                            location_label=loc_label,
                            annotated_image_path=annotated_rel_path,
                            model_weights=det_res.model_weights,
                            notes=notes or None,
                            inspection_code=inspection_code,
                        )
                        record = get_inspection(inspection_id)
                        if record:
                            pdf_path = generate_inspection_pdf(record)
                            rel_pdf = f"reports/generated/{Path(pdf_path).name}"
                            update_report_path(inspection_id, rel_pdf)
                            record["report_pdf_path"] = rel_pdf
                    else:
                        record = None

                st.session_state["last_img_result"] = {
                    "inspection_code": inspection_code,
                    "inspection_id": inspection_id,
                    "filename": uploaded_img.name,
                    "orig_rgb": bgr_to_rgb(bgr),
                    "annot_rgb": bgr_to_rgb(det_res.annotated_bgr),
                    "annot_png": encode_image_png_bytes(det_res.annotated_bgr),
                    "detections": det_res.detections,
                    "inference_ms": det_res.inference_ms,
                    "assessment": assessment,
                    "record": record,
                }

    if "last_img_result" in st.session_state:
        res_state = st.session_state["last_img_result"]
        assess = res_state["assessment"]
        st.divider()

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Condition Score", f"{assess.condition_score:.1f} / 100")
        m2.metric("Detected Defects", assess.total_detections)
        m3.metric("Damage Burden (B)", f"{assess.damage_burden:.5f}")
        m4.metric("Inference Time", f"{res_state['inference_ms']:.1f} ms")

        st.markdown(
            f"**Status:** {condition_badge_html(assess.condition_label)} &nbsp;&nbsp; "
            f"**Suggested Priority:** {assess.priority_level} &nbsp;&nbsp; "
            f"**Inspection ID:** `{res_state['inspection_code']}`",
            unsafe_allow_html=True,
        )

        col_a, col_b = st.columns(2)
        with col_a:
            st.image(res_state["orig_rgb"], caption=f"Original: {res_state['filename']}", width="stretch")
        with col_b:
            st.image(res_state["annot_rgb"], caption="Annotated YOLOv8n Detections", width="stretch")

        dl1, dl2 = st.columns(2)
        with dl1:
            st.download_button(
                "Download Annotated Image (PNG)",
                data=res_state["annot_png"],
                file_name=f"{res_state['inspection_code']}_annotated.png",
                mime="image/png",
                width="stretch",
            )
        with dl2:
            rec = res_state.get("record")
            if rec and rec.get("report_pdf_path"):
                pdf_full = resolve_project_path(rec["report_pdf_path"])
                if pdf_full.exists():
                    st.download_button(
                        "Download PDF Inspection Report",
                        data=pdf_full.read_bytes(),
                        file_name=pdf_full.name,
                        mime="application/pdf",
                        width="stretch",
                    )

        if res_state["detections"]:
            st.markdown("#### Detection Instances")
            df_det = pd.DataFrame(res_state["detections"])[
                ["class_code", "class_name", "confidence", "x1", "y1", "x2", "y2", "box_area", "weight"]
            ]
            st.dataframe(df_det, width="stretch", hide_index=True)
        else:
            st.info("No road damage bounding boxes exceeded the confidence threshold.")


# ---------------------------------------------------------------------------
# VIDEO DETECTION TAB
# ---------------------------------------------------------------------------
with tab_vid:
    uploaded_vid = st.file_uploader(
        "Upload a road survey video",
        type=cfg["upload"]["allowed_video_extensions"],
        key="vid_uploader",
    )

    v1, v2 = st.columns(2)
    frame_interval = v1.slider(
        "Process every Nth frame",
        min_value=5,
        max_value=60,
        value=int(cfg["upload"].get("default_frame_interval", 15)),
        step=5,
    )
    max_frames = v2.slider(
        "Maximum sampled frames",
        min_value=10,
        max_value=120,
        value=60,
        step=10,
    )

    if uploaded_vid is not None:
        vid_bytes = uploaded_vid.getvalue()
        ok_vid, vid_msg = validate_upload_file(uploaded_vid.name, len(vid_bytes), kind="video", config=cfg)
        if not ok_vid:
            st.error(vid_msg)
        else:
            st.markdown("#### Video Inspection Coordinates")
            vid_gps_mode = st.radio(
                "GPS source for video",
                ["Select Preset Location", "Manual Coordinates", "No GPS"],
                horizontal=True,
                key="vid_gps_mode",
            )
            v_lat: float | None = None
            v_lon: float | None = None
            v_gps_source = "none"
            v_loc_label: str | None = None

            if vid_gps_mode == "Select Preset Location":
                presets = cfg.get("gps", {}).get("presets", {})
                v_chosen = st.selectbox("Preset road location", list(presets.keys()), key="vid_preset")
                v_lat, v_lon = [float(x) for x in presets[v_chosen]]
                v_gps_source = "preset"
                v_loc_label = v_chosen
            elif vid_gps_mode == "Manual Coordinates":
                vg1, vg2, vg3 = st.columns(3)
                default_center = cfg.get("gps", {}).get("default_center", {})
                v_lat = vg1.number_input("Latitude", value=float(default_center.get("lat", 28.7041)), format="%.6f", key="vid_lat")
                v_lon = vg2.number_input("Longitude", value=float(default_center.get("lon", 77.1025)), format="%.6f", key="vid_lon")
                v_loc_label = vg3.text_input("Location label", value="Video Survey Corridor", key="vid_loc")
                v_gps_source = "manual"

            if st.button("Run Video Frame-Sampled Detection", type="primary", key="run_vid_btn"):
                if v_gps_source in ("manual", "preset"):
                    ok_vc, vc_msg = validate_coordinates(v_lat, v_lon)
                    if not ok_vc:
                        st.error(vc_msg)
                        st.stop()

                prog_bar = st.progress(0.0, text="Sampling video frames and running YOLOv8n...")
                inspection_code = generate_inspection_code()
                annot_vid_rel = f"reports/generated/{inspection_code}_annotated.mp4"
                annot_vid_abs = resolve_project_path(annot_vid_rel)

                def _on_progress(done: int, total: int) -> None:
                    prog_bar.progress(min(1.0, done / max(1, total)), text=f"Processed {done} / ~{total} sampled frames")

                vid_res = process_video_bytes(
                    vid_bytes,
                    uploaded_vid.name,
                    detector,
                    frame_interval=frame_interval,
                    max_frames=max_frames,
                    conf=conf_thresh,
                    iou=iou_thresh,
                    export_annotated_video=True,
                    annotated_output_path=annot_vid_abs,
                    progress_callback=_on_progress,
                )
                prog_bar.empty()

                assessment = scorer.assess(
                    vid_res.detections,
                    vid_res.frame_width,
                    vid_res.frame_height,
                    frames_processed=vid_res.frames_processed,
                )

                rep_rel: str | None = None
                if vid_res.representative_bgr is not None and save_to_db:
                    rep_rel = f"reports/generated/{inspection_code}_keyframe.png"
                    save_image_bgr(vid_res.representative_bgr, resolve_project_path(rep_rel))

                record = None
                if save_to_db:
                    vid_id, inspection_code = create_inspection(
                        source_type="video",
                        source_filename=uploaded_vid.name,
                        image_width=vid_res.frame_width,
                        image_height=vid_res.frame_height,
                        frames_processed=vid_res.frames_processed,
                        detections=vid_res.detections,
                        damage_burden=assessment.damage_burden,
                        condition_score=assessment.condition_score,
                        condition_label=assessment.condition_label,
                        priority_level=assessment.priority_level,
                        latitude=v_lat,
                        longitude=v_lon,
                        gps_source=v_gps_source,
                        location_label=v_loc_label,
                        annotated_image_path=rep_rel,
                        model_weights=str(detector.weights_path),
                        inspection_code=inspection_code,
                    )
                    record = get_inspection(vid_id)
                    if record:
                        pdf_path = generate_inspection_pdf(record)
                        rel_pdf = f"reports/generated/{Path(pdf_path).name}"
                        update_report_path(vid_id, rel_pdf)
                        record["report_pdf_path"] = rel_pdf

                st.session_state["last_vid_result"] = {
                    "inspection_code": inspection_code,
                    "vid_res": vid_res,
                    "assessment": assessment,
                    "record": record,
                }

    if "last_vid_result" in st.session_state:
        vstate = st.session_state["last_vid_result"]
        vres = vstate["vid_res"]
        vassess = vstate["assessment"]
        st.divider()

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Condition Score", f"{vassess.condition_score:.1f} / 100")
        m2.metric("Frames Sampled", vres.frames_processed)
        m3.metric("Total Detections", vassess.total_detections)
        m4.metric("Total Inference", f"{vres.total_inference_ms:.0f} ms")

        st.markdown(
            f"**Status:** {condition_badge_html(vassess.condition_label)} &nbsp;&nbsp; "
            f"**Suggested Priority:** {vassess.priority_level}",
            unsafe_allow_html=True,
        )

        if vres.keyframes:
            st.markdown("#### Annotated Sampled Keyframes")
            cols = st.columns(3)
            for idx, (fnum, frame_bgr, cnt) in enumerate(vres.keyframes[:6]):
                cols[idx % 3].image(
                    bgr_to_rgb(frame_bgr),
                    caption=f"Frame #{fnum} ({cnt} detections)",
                    width="stretch",
                )

        vrec = vstate.get("record")
        vdl1, vdl2 = st.columns(2)
        with vdl1:
            annot_vid_path = getattr(vres, "annotated_video_path", None)
            if annot_vid_path and Path(annot_vid_path).exists():
                st.download_button(
                    "Download Annotated Video (MP4)",
                    data=Path(annot_vid_path).read_bytes(),
                    file_name=Path(annot_vid_path).name,
                    mime="video/mp4",
                    width="stretch",
                )
        with vdl2:
            if vrec and vrec.get("report_pdf_path"):
                pdf_full = resolve_project_path(vrec["report_pdf_path"])
                if pdf_full.exists():
                    st.download_button(
                        "Download Video Inspection PDF Report",
                        data=pdf_full.read_bytes(),
                        file_name=pdf_full.name,
                        mime="application/pdf",
                        width="stretch",
                    )
