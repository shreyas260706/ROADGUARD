"""Analytics Dashboard reading live inspection data from SQLite."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from database.db import init_db
from database.operations import get_analytics_summary, list_inspections
from utils.helpers import load_config
from utils.ui_theme import apply_page_theme, render_hero, render_sidebar_status

apply_page_theme("Analytics Dashboard", page_icon="📊")
init_db()
render_sidebar_status()

cfg = load_config()
render_hero(
    "Infrastructure Analytics Dashboard",
    "Live operational metrics, damage class distributions, and road-condition trends computed from SQLite inspection records.",
)

summary = get_analytics_summary()
recent = list_inspections(limit=25)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total Inspections", summary["total_inspections"])
c2.metric("Detected Defects", summary["total_detections"])
c3.metric(
    "Average Condition Score",
    f"{summary['avg_condition_score']:.1f}" if summary["total_inspections"] else "N/A",
)
c4.metric("Poor Condition Count", summary["condition_counts"]["Poor"])
c5.metric("Geo-Tagged Inspections", summary["geotagged_count"])

if summary["total_inspections"] == 0:
    st.info(
        "No inspection records exist in SQLite yet. Go to **2 Detection** to analyze a road image "
        "or video and populate the dashboard."
    )
    st.stop()

col_left, col_right = st.columns(2)

with col_left:
    st.markdown("#### Damage Category Distribution")
    class_dist = summary["class_distribution"]
    if class_dist:
        df_cls = pd.DataFrame(class_dist)
        df_cls["label"] = df_cls["class_code"] + " - " + df_cls["class_name"]
        color_map = {
            f"{info['code']} - {info['name']}": info.get("color", "#3B82F6")
            for info in cfg.get("model", {}).get("classes", {}).values()
        }
        fig_cls = px.bar(
            df_cls,
            x="label",
            y="count",
            color="label",
            color_discrete_map=color_map,
            hover_data={"avg_confidence": ":.3f", "label": False},
            labels={"label": "Damage Class", "count": "Detections"},
            text="count",
        )
        fig_cls.update_layout(showlegend=False, margin=dict(t=20, b=20, l=10, r=10), height=350)
        st.plotly_chart(fig_cls, width="stretch")
    else:
        st.info("Inspections exist, but zero damage bounding boxes were detected.")

with col_right:
    st.markdown("#### Road Condition Status Breakdown")
    cond_counts = summary["condition_counts"]
    df_cond = pd.DataFrame(
        [
            {"Condition": k, "Count": v}
            for k, v in cond_counts.items()
            if v > 0
        ]
    )
    if not df_cond.empty:
        fig_cond = px.pie(
            df_cond,
            names="Condition",
            values="Count",
            hole=0.5,
            color="Condition",
            color_discrete_map={
                "Good": "#16A34A",
                "Moderate": "#D97706",
                "Poor": "#DC2626",
            },
        )
        fig_cond.update_layout(margin=dict(t=20, b=20, l=10, r=10), height=350)
        st.plotly_chart(fig_cond, width="stretch")

st.markdown("#### Condition Score Trend Across Inspections")
trend_df = pd.DataFrame(summary["trend"])
if not trend_df.empty:
    fig_trend = px.line(
        trend_df,
        x="inspection_code",
        y="condition_score",
        markers=True,
        hover_data=["created_at", "source_filename", "condition_label", "total_detections"],
        labels={"inspection_code": "Inspection ID", "condition_score": "Condition Score (0-100)"},
    )
    fig_trend.update_yaxes(range=[0, 105])
    fig_trend.update_layout(margin=dict(t=20, b=30, l=10, r=10), height=320)
    st.plotly_chart(fig_trend, width="stretch")

st.markdown("#### Recent Inspections")
df_recent = pd.DataFrame(recent)
display_cols = [
    "inspection_code",
    "created_at",
    "source_type",
    "source_filename",
    "total_detections",
    "condition_score",
    "condition_label",
    "priority_level",
    "gps_source",
]
available_cols = [c for c in display_cols if c in df_recent.columns]
st.dataframe(df_recent[available_cols], width="stretch", hide_index=True)
