"""Road Condition Scoring methodology, calibration details, and interactive explorer."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.condition_scorer import RoadConditionScorer
from database.db import init_db
from database.operations import get_inspection, list_inspections
from utils.helpers import load_config
from utils.metrics import load_model_metadata
from utils.ui_theme import apply_page_theme, condition_badge_html, render_hero, render_sidebar_status

apply_page_theme("Condition Assessment", page_icon="🧮")
init_db()
render_sidebar_status()

cfg = load_config()
scorer = RoadConditionScorer(cfg)
model_meta = load_model_metadata()

render_hero(
    "Visual Road Condition Assessment Methodology",
    "Transparent weighted-burden scoring model calibrated on validation samples, with explicit engineering scope boundaries.",
)

col1, col2 = st.columns([1.2, 1.0])

with col1:
    st.markdown("### Scoring Formula")
    st.latex(r"B = \frac{\sum_{i} \left(\text{weight}_i \times \text{bounding\_box\_area}_i\right)}{\text{image\_area} \times \text{frames\_processed}}")
    st.latex(r"\text{Condition Score} = 100 - \min\left(100,\; K \times B\right)")

    st.markdown(
        f"""
        - **Current Calibrated `K`:** `{scorer.calibration_k:.1f}`
          ({"Calibrated on RDD2022 validation set" if cfg.get("scoring", {}).get("calibrated") else "Initial baseline prior to calibration"})
        - **Condition Thresholds:**
          - **Good:** `>= {scorer.good_min:.0f}`
          - **Moderate:** `{scorer.moderate_min:.0f} – {scorer.good_min - 0.01:.2f}`
          - **Poor:** `< {scorer.moderate_min:.0f}`
        """
    )

with col2:
    st.markdown("### Damage Severity Weights")
    weight_rows = [
        {
            "Code": info["code"],
            "Damage Type": info["name"],
            "Weight": int(info["weight"]),
            "Rationale": {
                "D00": "Surface longitudinal cracking; early-stage maintenance",
                "D10": "Transverse cracking; moderate progression risk",
                "D20": "Interconnected fatigue cracking; structural distress indicator",
                "D40": "Open surface cavity; immediate safety & vehicle hazard",
            }.get(info["code"], ""),
        }
        for info in cfg.get("model", {}).get("classes", {}).values()
    ]
    st.dataframe(pd.DataFrame(weight_rows), width="stretch", hide_index=True)

calib_meta = model_meta.get("scoring_calibration")
if calib_meta:
    st.markdown("### Empirical Calibration Summary (Validation Split)")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Samples Evaluated", calib_meta.get("samples_evaluated", 0))
    c2.metric("Positive Samples", calib_meta.get("samples_with_detections", 0))
    c3.metric("Median Burden (Pos.)", f"{calib_meta.get('median_burden_positive', 0):.5f}")
    c4.metric("Calibrated K", f"{calib_meta.get('calibrated_k', scorer.calibration_k):.1f}")

st.divider()
st.markdown("### Inspect Score Breakdown for a Saved Record")
inspections = list_inspections(limit=50)
if inspections:
    options = {f"{r['inspection_code']} — {r['source_filename']} ({r['condition_score']:.1f})": r["id"] for r in inspections}
    selected_label = st.selectbox("Select saved inspection", list(options.keys()))
    rec = get_inspection(options[selected_label])
    if rec:
        recomputed = scorer.assess(
            rec["detections"],
            rec["image_width"],
            rec["image_height"],
            frames_processed=rec["frames_processed"],
        )
        st.markdown(
            f"**Score:** `{recomputed.condition_score:.2f} / 100` &nbsp;&nbsp; "
            f"**Label:** {condition_badge_html(recomputed.condition_label)} &nbsp;&nbsp; "
            f"**Priority:** {recomputed.priority_level}",
            unsafe_allow_html=True,
        )
        st.code(recomputed.formula_explanation, language="text")
        if recomputed.class_summary:
            st.dataframe(pd.DataFrame(recomputed.class_summary), width="stretch", hide_index=True)
        else:
            st.info("This inspection had zero detections (Condition Score = 100.0).")
else:
    st.info("No saved inspections yet. Run an inspection in **2 Detection** to trace its live score breakdown.")

st.divider()
st.markdown("### Interactive Formula Sensitivity Explorer")
st.caption("Explore how defect type and visible bounding-box coverage affect the visual screening score.")
sc1, sc2, sc3 = st.columns(3)
sim_class = sc1.selectbox("Simulated Defect Class", ["D00", "D10", "D20", "D40"], index=3)
sim_count = sc2.slider("Number of Defects", 0, 10, 2)
sim_area_pct = sc3.slider("Avg Box Area (% of Image)", 0.1, 10.0, 1.5, step=0.1)

sim_weight = next(
    (float(info["weight"]) for info in cfg["model"]["classes"].values() if info["code"] == sim_class),
    1.0,
)
ref_w, ref_h = 1000, 1000
box_px = (sim_area_pct / 100.0) * (ref_w * ref_h)
sim_dets = [{"class_code": sim_class, "class_name": sim_class, "weight": sim_weight, "box_area": box_px, "confidence": 0.8}] * sim_count
sim_assess = scorer.assess(sim_dets, ref_w, ref_h)
st.markdown(
    f"Simulated Result → **Score:** `{sim_assess.condition_score:.1f} / 100` | "
    f"**Status:** {condition_badge_html(sim_assess.condition_label)} | "
    f"**Burden B:** `{sim_assess.damage_burden:.5f}`",
    unsafe_allow_html=True,
)

st.markdown("### Important Engineering Limitations")
st.warning(
    "- **2D Surface Approximation:** Bounding boxes approximate visible surface area, not exact crack width or area.\n"
    "- **No Depth Measurement:** Monocular images cannot measure pothole depth or rutting volume.\n"
    "- **No Roughness / IRI:** The score does not measure ride quality or International Roughness Index.\n"
    "- **No Subsurface Integrity:** Internal pavement layers, moisture, and load-bearing strength cannot be inferred.\n"
    "- **Academic Prototype:** Outputs are visual screening indicators only, not certified civil-engineering evaluations."
)
