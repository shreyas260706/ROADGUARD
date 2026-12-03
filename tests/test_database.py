"""Unit tests for SQLite database schema, CRUD, and analytics queries."""

from __future__ import annotations

from pathlib import Path

from database.db import init_db
from database.operations import (
    create_inspection,
    delete_inspection,
    get_analytics_summary,
    get_inspection,
    list_geotagged_inspections,
    list_inspections,
    update_report_path,
)


def test_database_crud_and_analytics(tmp_path: Path) -> None:
    db_file = tmp_path / "test_rg.db"
    init_db(db_file)

    dets = [
        {
            "frame_index": 0,
            "class_id": 3,
            "class_code": "D40",
            "class_name": "Pothole",
            "confidence": 0.85,
            "x1": 10.0,
            "y1": 20.0,
            "x2": 110.0,
            "y2": 120.0,
            "box_area": 10000.0,
            "weight": 4.0,
        }
    ]
    insp_id, code = create_inspection(
        source_type="image",
        source_filename="road1.jpg",
        image_width=640,
        image_height=640,
        frames_processed=1,
        detections=dets,
        damage_burden=0.0976,
        condition_score=56.08,
        condition_label="Moderate",
        priority_level="Medium — Scheduled Maintenance",
        latitude=28.7196,
        longitude=77.0661,
        gps_source="manual",
        location_label="MAIT Rohini",
        db_path=db_file,
    )

    fetched = get_inspection(insp_id, db_path=db_file)
    assert fetched is not None
    assert fetched["inspection_code"] == code
    assert len(fetched["detections"]) == 1
    assert fetched["detections"][0]["class_code"] == "D40"

    update_report_path(insp_id, "reports/generated/sample.pdf", db_path=db_file)
    fetched2 = get_inspection(insp_id, db_path=db_file)
    assert fetched2 is not None and fetched2["report_pdf_path"] == "reports/generated/sample.pdf"

    assert len(list_inspections(db_path=db_file)) == 1
    assert len(list_geotagged_inspections(db_path=db_file)) == 1

    summary = get_analytics_summary(db_path=db_file)
    assert summary["total_inspections"] == 1
    assert summary["total_detections"] == 1
    assert summary["condition_counts"]["Moderate"] == 1
    assert summary["geotagged_count"] == 1

    assert delete_inspection(insp_id, db_path=db_file) is True
    assert get_inspection(insp_id, db_path=db_file) is None
