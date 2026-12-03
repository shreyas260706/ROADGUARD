"""Automated PDF inspection report generator using ReportLab."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from utils.helpers import load_config, resolve_project_path


def _condition_color(label: str) -> colors.Color:
    """Return ReportLab color matching condition label."""
    if label == "Good":
        return colors.HexColor("#16A34A")
    if label == "Moderate":
        return colors.HexColor("#D97706")
    return colors.HexColor("#DC2626")


def generate_inspection_pdf(
    inspection: dict[str, Any],
    output_path: str | Path | None = None,
) -> Path:
    """Generate a structured PDF report for a stored inspection record."""
    cfg = load_config()
    reports_dir = resolve_project_path(cfg.get("reports", {}).get("output_dir", "reports/generated"))
    reports_dir.mkdir(parents=True, exist_ok=True)

    code = inspection.get("inspection_code", f"RG-{inspection.get('id', 'REPORT')}")
    pdf_path = Path(output_path) if output_path else reports_dir / f"{code}.pdf"
    if not pdf_path.is_absolute():
        pdf_path = resolve_project_path(pdf_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=1.6 * cm,
        leftMargin=1.6 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=f"ROADGUARD AI Inspection Report - {code}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RGTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.white,
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "RGSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#CBD5E1"),
    )
    h2_style = ParagraphStyle(
        "RGH2",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "RGBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )
    note_style = ParagraphStyle(
        "RGNote",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#475569"),
    )

    elements: list[Any] = []

    # Branded Header Banner
    header_table = Table(
        [
            [Paragraph("ROADGUARD AI", title_style)],
            [Paragraph("Automated Road Damage Detection & Visual Condition Screening Report", sub_style)],
        ],
        colWidths=[17.8 * cm],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (0, 0), 12),
                ("BOTTOMPADDING", (0, 1), (0, 1), 12),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, 0.4 * cm))

    # Metadata & GPS Summary
    lat = inspection.get("latitude")
    lon = inspection.get("longitude")
    gps_text = (
        f"{float(lat):.5f}, {float(lon):.5f} ({inspection.get('gps_source', 'none').upper()})"
        if lat is not None and lon is not None
        else "Not available"
    )
    loc_label = inspection.get("location_label") or "Unspecified location"

    meta_rows = [
        ["Inspection ID", str(code), "Date / Time", str(inspection.get("created_at", "-"))],
        [
            "Source File",
            f"{inspection.get('source_filename', '-')} ({inspection.get('source_type', 'image').upper()})",
            "Resolution",
            f"{inspection.get('image_width', 0)} x {inspection.get('image_height', 0)} px",
        ],
        [
            "Frames Processed",
            str(inspection.get("frames_processed", 1)),
            "Total Detections",
            str(inspection.get("total_detections", 0)),
        ],
        ["GPS Coordinates", gps_text, "Location Label", str(loc_label)],
    ]
    meta_table = Table(meta_rows, colWidths=[3.3 * cm, 5.6 * cm, 3.3 * cm, 5.6 * cm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 0.35 * cm))

    # Condition Assessment Box
    score = float(inspection.get("condition_score", 100.0))
    label = str(inspection.get("condition_label", "Good"))
    burden = float(inspection.get("damage_burden", 0.0))
    priority = str(inspection.get("priority_level", "Low — Routine Monitoring"))
    cond_color = _condition_color(label)

    elements.append(Paragraph("Visual Road Condition Summary", h2_style))
    score_table = Table(
        [
            ["Condition Score", "Status Label", "Damage Burden (B)", "Suggested Priority"],
            [f"{score:.1f} / 100", label, f"{burden:.5f}", priority],
        ],
        colWidths=[3.6 * cm, 3.2 * cm, 3.8 * cm, 7.2 * cm],
    )
    score_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("TEXTCOLOR", (1, 1), (1, 1), cond_color),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("ALIGN", (0, 0), (2, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(score_table)
    elements.append(Spacer(1, 0.3 * cm))

    # Annotated Image Preview
    annotated_rel = inspection.get("annotated_image_path")
    if annotated_rel:
        img_path = resolve_project_path(annotated_rel)
        if img_path.exists():
            elements.append(Paragraph("Annotated Detection Output", h2_style))
            w_px = max(1, int(inspection.get("image_width", 640)))
            h_px = max(1, int(inspection.get("image_height", 480)))
            max_w = 17.0 * cm
            max_h = 9.0 * cm
            scale = min(max_w / w_px, max_h / h_px)
            rl_img = RLImage(str(img_path), width=w_px * scale, height=h_px * scale)
            elements.append(rl_img)
            elements.append(Spacer(1, 0.3 * cm))

    # Detections Summary by Category
    detections = inspection.get("detections", [])
    elements.append(Paragraph("Detected Damage Breakdown", h2_style))
    if not detections:
        elements.append(Paragraph("No road damage instances were detected above the configured threshold.", body_style))
    else:
        grouped: dict[str, dict[str, Any]] = {}
        for det in detections:
            dcode = str(det.get("class_code", "UNK"))
            if dcode not in grouped:
                grouped[dcode] = {
                    "code": dcode,
                    "name": str(det.get("class_name", dcode)),
                    "count": 0,
                    "confs": [],
                    "area": 0.0,
                    "weight": float(det.get("weight", 1.0)),
                }
            grouped[dcode]["count"] += 1
            grouped[dcode]["confs"].append(float(det.get("confidence", 0.0)))
            grouped[dcode]["area"] += float(det.get("box_area", 0.0))

        summary_rows = [["Code", "Damage Category", "Weight", "Count", "Avg Conf.", "Total Box Area (px^2)"]]
        for item in sorted(grouped.values(), key=lambda x: x["count"], reverse=True):
            avg_c = sum(item["confs"]) / len(item["confs"])
            summary_rows.append(
                [
                    item["code"],
                    item["name"],
                    f"{item['weight']:.0f}",
                    str(item["count"]),
                    f"{avg_c:.2f}",
                    f"{item['area']:,.0f}",
                ]
            )
        summary_table = Table(summary_rows, colWidths=[2.0 * cm, 5.2 * cm, 2.0 * cm, 2.0 * cm, 2.6 * cm, 4.0 * cm])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ALIGN", (2, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(summary_table)

        # Top individual detections (capped at 20 rows for clean pagination)
        elements.append(Spacer(1, 0.25 * cm))
        elements.append(Paragraph("Top Detection Instances (up to 20 by confidence)", h2_style))
        det_rows = [["#", "Frame", "Class", "Confidence", "Bounding Box [x1, y1, x2, y2]", "Area (px^2)"]]
        top_dets = sorted(detections, key=lambda d: float(d.get("confidence", 0.0)), reverse=True)[:20]
        for idx, d in enumerate(top_dets, start=1):
            bbox_str = f"[{d['x1']:.0f}, {d['y1']:.0f}, {d['x2']:.0f}, {d['y2']:.0f}]"
            det_rows.append(
                [
                    str(idx),
                    str(d.get("frame_index", 0)),
                    f"{d['class_code']} ({d['class_name']})",
                    f"{float(d['confidence']):.3f}",
                    bbox_str,
                    f"{float(d['box_area']):,.0f}",
                ]
            )
        det_table = Table(det_rows, colWidths=[1.0 * cm, 1.5 * cm, 5.0 * cm, 2.3 * cm, 5.0 * cm, 3.0 * cm])
        det_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.0),
                    ("ALIGN", (0, 0), (1, -1), "CENTER"),
                    ("ALIGN", (3, 0), (3, -1), "CENTER"),
                    ("ALIGN", (5, 0), (5, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        elements.append(det_table)

    # Methodology & Disclaimer
    elements.append(Spacer(1, 0.35 * cm))
    elements.append(Paragraph("Methodology & Limitations", h2_style))
    disclaimer = cfg.get("app", {}).get(
        "disclaimer",
        "Academic visual screening prototype only — not a certified civil-engineering assessment.",
    )
    elements.append(
        Paragraph(
            "Condition Score = 100 - min(100, K x B), where B = Sum(weight_i x bounding_box_area_i) / reference_area. "
            "Weights reflect relative visual severity (D00=1, D10=2, D20=3, D40=4). Bounding boxes approximate visible "
            "surface area only; the system cannot measure pothole depth, International Roughness Index (IRI), or subsurface "
            "structural integrity. EXIF GPS coordinates represent camera capture location, not per-defect survey coordinates.",
            note_style,
        )
    )
    elements.append(Spacer(1, 0.15 * cm))
    elements.append(Paragraph(f"<b>Disclaimer:</b> {disclaimer}", note_style))

    doc.build(elements)
    return pdf_path
