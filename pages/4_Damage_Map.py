"""Interactive Folium GIS Map for geo-tagged road inspections."""

from __future__ import annotations

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from database.db import init_db
from database.operations import list_geotagged_inspections
from utils.helpers import load_config
from utils.ui_theme import apply_page_theme, render_hero, render_sidebar_status

apply_page_theme("Damage Map", page_icon="🗺️")
init_db()
render_sidebar_status()

cfg = load_config()
render_hero(
    "Geospatial Road Damage Map",
    "Interactive map of geo-tagged inspections color-coded by visual road condition score.",
)

records = list_geotagged_inspections()
cond_filter = st.radio(
    "Filter markers by condition",
    ["All", "Good", "Moderate", "Poor"],
    horizontal=True,
)

if cond_filter != "All":
    records = [r for r in records if r["condition_label"] == cond_filter]

if not records:
    st.info(
        "No geo-tagged inspections match the current filter. Upload an image with EXIF GPS or select "
        "a preset/manual location on the **2 Detection** page."
    )
    st.stop()

avg_lat = sum(float(r["latitude"]) for r in records) / len(records)
avg_lon = sum(float(r["longitude"]) for r in records) / len(records)

fmap = folium.Map(location=[avg_lat, avg_lon], zoom_start=11, tiles="OpenStreetMap")

color_lookup = {
    "Good": "green",
    "Moderate": "orange",
    "Poor": "red",
}

for r in records:
    marker_color = color_lookup.get(r["condition_label"], "blue")
    popup_html = (
        f"<b>{r['inspection_code']}</b><br>"
        f"Location: {r.get('location_label') or 'Field Site'}<br>"
        f"Condition: <b>{r['condition_label']}</b> ({r['condition_score']:.1f}/100)<br>"
        f"Detections: {r['total_detections']}<br>"
        f"Source: {r['source_filename']} ({r['source_type']})<br>"
        f"GPS: {r['latitude']:.5f}, {r['longitude']:.5f} [{r['gps_source'].upper()}]<br>"
        f"Date: {r['created_at']}"
    )
    folium.Marker(
        location=[float(r["latitude"]), float(r["longitude"])],
        popup=folium.Popup(popup_html, max_width=280),
        tooltip=f"{r['inspection_code']} | {r['condition_label']} ({r['condition_score']:.1f})",
        icon=folium.Icon(color=marker_color, icon="info-sign"),
    ).add_to(fmap)

st_folium(fmap, width=None, height=500, returned_objects=[])

st.caption(
    "Note: EXIF GPS coordinates represent the image capture location (camera position), not the exact "
    "surveyed coordinates of individual bounding-box detections."
)

df_geo = pd.DataFrame(records)[
    [
        "inspection_code",
        "location_label",
        "condition_label",
        "condition_score",
        "total_detections",
        "latitude",
        "longitude",
        "gps_source",
        "created_at",
    ]
]
st.dataframe(df_geo, width="stretch", hide_index=True)
