"""CRUD and analytics query operations for ROADGUARD AI SQLite database."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from database.db import get_connection
from utils.helpers import generate_inspection_code, utc_now_iso


def create_inspection(
    *,
    source_type: str,
    source_filename: str,
    image_width: int,
    image_height: int,
    frames_processed: int,
    detections: list[dict[str, Any]],
    damage_burden: float,
    condition_score: float,
    condition_label: str,
    priority_level: str,
    latitude: float | None = None,
    longitude: float | None = None,
    gps_source: str = "none",
    location_label: str | None = None,
    annotated_image_path: str | None = None,
    report_pdf_path: str | None = None,
    model_weights: str | None = None,
    notes: str | None = None,
    inspection_code: str | None = None,
    created_at: str | None = None,
    db_path: str | Path | None = None,
) -> tuple[int, str]:
    """Insert an inspection record and its detections. Returns (id, inspection_code)."""
    code = inspection_code or generate_inspection_code()
    timestamp = created_at or utc_now_iso()

    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO inspections (
                inspection_code, created_at, source_type, source_filename,
                image_width, image_height, frames_processed, total_detections,
                damage_burden, condition_score, condition_label, priority_level,
                latitude, longitude, gps_source, location_label,
                annotated_image_path, report_pdf_path, model_weights, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                code,
                timestamp,
                source_type,
                source_filename,
                int(image_width),
                int(image_height),
                int(frames_processed),
                len(detections),
                float(damage_burden),
                float(condition_score),
                condition_label,
                priority_level,
                latitude,
                longitude,
                gps_source,
                location_label,
                annotated_image_path,
                report_pdf_path,
                model_weights,
                notes,
            ),
        )
        inspection_id = int(cur.lastrowid)

        if detections:
            conn.executemany(
                """
                INSERT INTO detections (
                    inspection_id, frame_index, class_id, class_code, class_name,
                    confidence, x1, y1, x2, y2, box_area, weight
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        inspection_id,
                        int(d.get("frame_index", 0)),
                        int(d["class_id"]),
                        str(d["class_code"]),
                        str(d["class_name"]),
                        float(d["confidence"]),
                        float(d["x1"]),
                        float(d["y1"]),
                        float(d["x2"]),
                        float(d["y2"]),
                        float(d["box_area"]),
                        float(d.get("weight", 1.0)),
                    )
                    for d in detections
                ],
            )

    return inspection_id, code


def get_inspection(
    inspection_id: int,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    """Fetch a single inspection with its detection rows."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM inspections WHERE id = ?",
            (int(inspection_id),),
        ).fetchone()
        if row is None:
            return None
        det_rows = conn.execute(
            "SELECT * FROM detections WHERE inspection_id = ? ORDER BY frame_index ASC, confidence DESC",
            (int(inspection_id),),
        ).fetchall()

    record = dict(row)
    record["detections"] = [dict(d) for d in det_rows]
    return record


def list_inspections(
    *,
    condition_filter: str | None = None,
    source_filter: str | None = None,
    limit: int = 200,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """List inspections ordered from newest to oldest with optional filters."""
    clauses: list[str] = []
    params: list[Any] = []

    if condition_filter and condition_filter != "All":
        clauses.append("condition_label = ?")
        params.append(condition_filter)
    if source_filter and source_filter != "All":
        clauses.append("source_type = ?")
        params.append(source_filter)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(int(limit))

    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM inspections {where_sql} ORDER BY id DESC LIMIT ?",
            params,
        ).fetchall()
    return [dict(r) for r in rows]


def list_geotagged_inspections(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    """Return all inspections that have valid latitude and longitude."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM inspections
            WHERE latitude IS NOT NULL AND longitude IS NOT NULL
            ORDER BY id DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def update_report_path(
    inspection_id: int,
    report_pdf_path: str,
    db_path: str | Path | None = None,
) -> None:
    """Persist the generated PDF report path on an inspection record."""
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE inspections SET report_pdf_path = ? WHERE id = ?",
            (report_pdf_path, int(inspection_id)),
        )


def delete_inspection(
    inspection_id: int,
    db_path: str | Path | None = None,
) -> bool:
    """Delete an inspection record (detections cascade). Returns True if deleted."""
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM inspections WHERE id = ?",
            (int(inspection_id),),
        )
        return cur.rowcount > 0


def get_analytics_summary(db_path: str | Path | None = None) -> dict[str, Any]:
    """Compute dashboard aggregates directly from SQLite tables."""
    with get_connection(db_path) as conn:
        agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total_inspections,
                COALESCE(SUM(total_detections), 0) AS total_detections,
                COALESCE(AVG(condition_score), 0.0) AS avg_condition_score,
                SUM(CASE WHEN condition_label = 'Good' THEN 1 ELSE 0 END) AS good_count,
                SUM(CASE WHEN condition_label = 'Moderate' THEN 1 ELSE 0 END) AS moderate_count,
                SUM(CASE WHEN condition_label = 'Poor' THEN 1 ELSE 0 END) AS poor_count,
                SUM(CASE WHEN latitude IS NOT NULL AND longitude IS NOT NULL THEN 1 ELSE 0 END) AS geotagged_count
            FROM inspections
            """
        ).fetchone()

        class_rows = conn.execute(
            """
            SELECT class_code, class_name, COUNT(*) AS count, AVG(confidence) AS avg_confidence
            FROM detections
            GROUP BY class_code, class_name
            ORDER BY count DESC
            """
        ).fetchall()

        trend_rows = conn.execute(
            """
            SELECT id, inspection_code, created_at, source_filename, source_type,
                   condition_score, condition_label, total_detections, damage_burden
            FROM inspections
            ORDER BY id ASC
            """
        ).fetchall()

    return {
        "total_inspections": int(agg["total_inspections"] or 0),
        "total_detections": int(agg["total_detections"] or 0),
        "avg_condition_score": round(float(agg["avg_condition_score"] or 0.0), 2),
        "condition_counts": {
            "Good": int(agg["good_count"] or 0),
            "Moderate": int(agg["moderate_count"] or 0),
            "Poor": int(agg["poor_count"] or 0),
        },
        "geotagged_count": int(agg["geotagged_count"] or 0),
        "class_distribution": [dict(r) for r in class_rows],
        "trend": [dict(r) for r in trend_rows],
    }
