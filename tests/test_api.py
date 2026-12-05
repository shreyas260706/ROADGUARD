"""Smoke and integration tests for FastAPI backend (api.py)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from api import app

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_api_health_dashboard_inspections_and_csv() -> None:
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        d = client.get("/api/dashboard")
        assert d.status_code == 200
        payload = d.json()
        assert "kpis" in payload
        assert "class_distribution" in payload
        assert len(payload["class_distribution"]) == 4

        ls = client.get("/api/inspections")
        assert ls.status_code == 200
        assert "inspections" in ls.json()
        assert "geotagged" in ls.json()

        csv_resp = client.get("/api/reports/export/csv")
        assert csv_resp.status_code == 200
        assert "inspection_code" in csv_resp.text


def test_api_detect_and_delete_roundtrip() -> None:
    sample_path = PROJECT_ROOT / "data" / "sample_inputs" / "sample_closeup_pothole.jpg"
    if sample_path.exists():
        raw_bytes = sample_path.read_bytes()
        fname = sample_path.name
    else:
        buf = BytesIO()
        Image.new("RGB", (640, 480), color=(90, 90, 90)).save(buf, format="JPEG")
        raw_bytes = buf.getvalue()
        fname = "test_road.jpg"

    with TestClient(app) as client:
        resp = client.post(
            "/api/detect",
            files={"file": (fname, raw_bytes, "image/jpeg")},
            data={
                "conf": "0.25",
                "iou": "0.45",
                "gps_mode": "preset",
                "latitude": "28.7196",
                "longitude": "77.0661",
                "location_label": "MAIT Rohini Test",
                "save_to_db": "true",
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        iid = data["inspection_id"]
        assert iid is not None
        assert data["annotated_image_data_url"].startswith("data:image/png;base64,")
        assert 0.0 <= data["assessment"]["condition_score"] <= 100.0

        # Verify PDF report endpoint
        pdf_resp = client.get(f"/api/reports/{iid}/pdf")
        assert pdf_resp.status_code == 200
        assert pdf_resp.content[:4] == b"%PDF"

        # Clean up test record so seeded DB stays clean
        del_resp = client.delete(f"/api/inspections/{iid}")
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted"] is True
