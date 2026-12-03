"""ROADGUARD AI — Main Landing & System Overview Application."""

from __future__ import annotations

import streamlit as st

from core.detector import RoadDamageDetector
from database.db import init_db
from database.operations import get_analytics_summary
from utils.helpers import load_config, resolve_project_path
from utils.metrics import load_model_metadata
from utils.ui_theme import apply_page_theme, render_hero, render_sidebar_status

apply_page_theme("Home", page_icon="🛣️")
init_db()
render_sidebar_status()

cfg = load_config()
render_hero(
    "ROADGUARD AI — Road Damage Detection & Infrastructure Monitoring",
    "Automated visual road surface screening powered by fine-tuned YOLOv8n (RDD2022 India), "
    "explainable condition scoring, EXIF/GIS mapping, and PDF reporting.",
)

detector = RoadDamageDetector()
summary = get_analytics_summary()
model_meta = load_model_metadata()

col1, col2, col3, col4 = st.columns(4)
with col1:
    status_label = "Ready (best.pt)" if detector.is_ready() else "Weights Missing"
    st.metric("Detection Engine", status_label)
with col2:
    st.metric("Total Inspections", summary["total_inspections"])
with col3:
    st.metric("Total Defects Logged", summary["total_detections"])
with col4:
    avg_score = summary["avg_condition_score"]
    st.metric("Avg Condition Score", f"{avg_score:.1f} / 100" if summary["total_inspections"] else "N/A")

if not detector.is_ready():
    st.warning(detector.load_error)

st.markdown("### System Workflow")
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(
        '<div class="rg-card"><strong>1. Detect</strong><br/>Upload road images or videos for YOLOv8n '
        'detection across D00, D10, D20, and D40 damage classes.</div>',
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        '<div class="rg-card"><strong>2. Score</strong><br/>Compute weighted damage burden '
        '<code>B</code> and calibrated visual Condition Score (0–100) with priority tier.</div>',
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        '<div class="rg-card"><strong>3. Map & Store</strong><br/>Extract EXIF GPS or tag coordinates '
        'manually; persist inspections in SQLite and plot on Folium maps.</div>',
        unsafe_allow_html=True,
    )
with c4:
    st.markdown(
        '<div class="rg-card"><strong>4. Analyze & Report</strong><br/>Explore live Plotly analytics '
        'and export branded ReportLab PDF inspection reports.</div>',
        unsafe_allow_html=True,
    )

left, right = st.columns([1.2, 1.0])
with left:
    st.markdown("### Model & Validation Summary")
    val_metrics = model_meta.get("validation_metrics", {})
    if val_metrics:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("mAP@50", f"{val_metrics.get('map50', 0):.3f}")
        m2.metric("mAP@50-95", f"{val_metrics.get('map50_95', 0):.3f}")
        m3.metric("Precision", f"{val_metrics.get('precision', 0):.3f}")
        m4.metric("Recall", f"{val_metrics.get('recall', 0):.3f}")
        st.caption(
            f"Architecture: {model_meta.get('model_architecture', 'YOLOv8n')} | "
            f"Dataset: {model_meta.get('dataset', {}).get('name', 'RDD2022 India')} | "
            f"Evaluated: {model_meta.get('evaluated_at', '-')}"
        )
    else:
        st.info(
            "Validation metrics will appear here automatically once `training/evaluate.py` runs "
            "and writes `models/model_config.yaml`."
        )

    eval_img = resolve_project_path("assets/eval/confusion_matrix_normalized.png")
    if eval_img.exists():
        st.image(str(eval_img), caption="Normalized Confusion Matrix (Validation Set)", width="stretch")

with right:
    st.markdown("### Navigation Guide")
    st.markdown(
        """
        Use the sidebar pages to operate the platform:
        - **1 Dashboard:** Live database KPIs, class distributions, condition breakdown, and trends.
        - **2 Detection:** Upload images or videos, adjust confidence/stride, extract/set GPS, save to DB, and export PDF.
        - **3 Condition Assessment:** Interactive scoring formula breakdown, weights, calibration `K`, and limitations.
        - **4 Damage Map:** Interactive Folium map of geo-tagged inspections color-coded by condition.
        - **5 Reports & History:** Browse saved SQLite records, inspect details, download PDFs, or delete entries.
        """
    )

st.markdown(
    f'<div class="rg-disclaimer"><strong>Scope Notice:</strong> {cfg["app"]["disclaimer"]}</div>',
    unsafe_allow_html=True,
)
