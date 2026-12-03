"""Inspection History, Detailed Viewer, PDF Export, and Record Management."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import streamlit as st

from core.report_generator import generate_inspection_pdf
from database.db import init_db
from database.operations import (
    delete_inspection,
    get_inspection,
    list_inspections,
    update_report_path,
)
from utils.helpers import resolve_project_path
from utils.ui_theme import (
    apply_page_theme,
    condition_badge_html,
    render_hero,
    render_sidebar_status,
)

apply_page_theme("Reports & History", page_icon="📄")
init_db()
render_sidebar_status()

render_hero(
    "Inspection History & PDF Reports",
    "Browse stored SQLite inspections, inspect detection tables, download automated PDF reports, or remove records.",
)

f1, f2 = st.columns(2)
cond_filter = f1.selectbox("Filter by Condition", ["All", "Good", "Moderate", "Poor"])
src_filter = f2.selectbox("Filter by Source Type", ["All", "image", "video"])

records = list_inspections(condition_filter=cond_filter, source_filter=src_filter, limit=200)

if not records:
    st.info("No saved inspection records match the selected filters.")
    st.stop()

df_hist = pd.DataFrame(records)[
    [
        "id",
        "inspection_code",
        "created_at",
        "source_type",
        "source_filename",
        "total_detections",
        "condition_score",
        "condition_label",
        "gps_source",
    ]
]
st.dataframe(df_hist, width="stretch", hide_index=True)

st.divider()
options = {
    f"{r['inspection_code']} | {r['source_filename']} | {r['condition_label']} ({r['condition_score']:.1f})": r["id"]
    for r in records
}
selected_label = st.selectbox("Select an inspection to view or export", list(options.keys()))
selected_id = options[selected_label]
detail = get_inspection(selected_id)

if detail:
    left, right = st.columns([1.15, 1.0])
    with left:
        st.markdown(f"### {detail['inspection_code']}")
        st.markdown(
            f"**Condition:** {condition_badge_html(detail['condition_label'])} "
            f"**({detail['condition_score']:.1f} / 100)** &nbsp;&nbsp; "
            f"**Priority:** {detail['priority_level']}",
            unsafe_allow_html=True,
        )
        st.markdown(
            f"- **Source:** `{detail['source_filename']}` ({detail['source_type']})\n"
            f"- **Timestamp:** `{detail['created_at']}`\n"
            f"- **Resolution:** `{detail['image_width']} x {detail['image_height']}` "
            f"(Frames processed: `{detail['frames_processed']}`)\n"
            f"- **Damage Burden (B):** `{detail['damage_burden']:.6f}`\n"
            f"- **GPS:** "
            + (
                f"`{detail['latitude']:.5f}, {detail['longitude']:.5f}` ({detail['gps_source'].upper()} — {detail.get('location_label') or ''})"
                if detail["latitude"] is not None and detail["longitude"] is not None
                else "Not available"
            )
        )
        if detail.get("notes"):
            st.caption(f"Notes: {detail['notes']}")

        # PDF Export
        pdf_rel = detail.get("report_pdf_path")
        pdf_abs = resolve_project_path(pdf_rel) if pdf_rel else None
        if pdf_abs is None or not pdf_abs.exists():
            if st.button("Generate PDF Report", type="primary"):
                generated = generate_inspection_pdf(detail)
                rel = f"reports/generated/{Path(generated).name}"
                update_report_path(selected_id, rel)
                st.rerun()
        else:
            b1, b2 = st.columns(2)
            b1.download_button(
                "Download PDF Report",
                data=pdf_abs.read_bytes(),
                file_name=pdf_abs.name,
                mime="application/pdf",
                width="stretch",
            )
            if b2.button("Regenerate PDF", width="stretch"):
                generated = generate_inspection_pdf(detail)
                rel = f"reports/generated/{Path(generated).name}"
                update_report_path(selected_id, rel)
                st.rerun()

        # Delete Record
        with st.expander("Delete Inspection Record"):
            st.warning("This permanently deletes the inspection and its detections from SQLite.")
            if st.button("Confirm Delete", type="secondary", key=f"del_{selected_id}"):
                for path_key in ("annotated_image_path", "report_pdf_path"):
                    rel_file = detail.get(path_key)
                    if rel_file:
                        resolve_project_path(rel_file).unlink(missing_ok=True)
                delete_inspection(selected_id)
                st.success(f"Deleted {detail['inspection_code']}.")
                st.rerun()

    with right:
        annot_rel = detail.get("annotated_image_path")
        if annot_rel:
            annot_abs = resolve_project_path(annot_rel)
            if annot_abs.exists():
                st.image(str(annot_abs), caption="Saved Annotated Output", width="stretch")
            else:
                st.info("Annotated preview image file not found on disk.")
        else:
            st.info("No annotated image saved for this inspection.")

    if detail["detections"]:
        st.markdown("#### Stored Detections")
        df_d = pd.DataFrame(detail["detections"])[
            ["frame_index", "class_code", "class_name", "confidence", "x1", "y1", "x2", "y2", "box_area", "weight"]
        ]
        st.dataframe(df_d, width="stretch", hide_index=True)
