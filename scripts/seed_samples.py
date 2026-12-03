"""Seed SQLite database and generated PDF reports using real validation images and trained best.pt."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys

from PIL import Image, TiffImagePlugin

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.condition_scorer import RoadConditionScorer
from core.detector import RoadDamageDetector
from core.gps_extractor import extract_gps_from_bytes
from core.preprocessing import decode_image_bytes
from core.report_generator import generate_inspection_pdf
from database.db import get_connection, init_db
from database.operations import create_inspection, get_inspection, list_inspections, update_report_path
from utils.helpers import load_config, resolve_project_path
from utils.image_utils import save_image_bgr


def _build_gps_exif(lat: float, lon: float) -> Image.Exif:
    """Construct standard PIL Exif object containing GPSLatitude and GPSLongitude."""
    def _to_dms_rationals(decimal_deg: float) -> tuple[TiffImagePlugin.IFDRational, ...]:
        abs_val = abs(decimal_deg)
        deg = int(abs_val)
        minutes_full = (abs_val - deg) * 60.0
        minutes = int(minutes_full)
        seconds = round((minutes_full - minutes) * 60.0 * 100.0)
        return (
            TiffImagePlugin.IFDRational(deg, 1),
            TiffImagePlugin.IFDRational(minutes, 1),
            TiffImagePlugin.IFDRational(seconds, 100),
        )

    exif = Image.Exif()
    gps_ifd = {
        1: "N" if lat >= 0 else "S",
        2: _to_dms_rationals(lat),
        3: "E" if lon >= 0 else "W",
        4: _to_dms_rationals(lon),
    }
    exif[0x8825] = gps_ifd
    return exif


def _select_diverse_val_images(
    detector: RoadDamageDetector,
    scorer: RoadConditionScorer,
) -> list[tuple[Path, str]]:
    """Pick 6 real RDD2022 validation images covering Good, Moderate, Poor & diverse defect classes."""
    val_img_dir = PROJECT_ROOT / "data" / "yolo_india" / "images" / "val"
    if not val_img_dir.exists():
        raise FileNotFoundError(f"Validation image directory not found: {val_img_dir}")

    poor_imgs: list[tuple[Path, str]] = []
    moderate_imgs: list[tuple[Path, str]] = []
    good_damaged_imgs: list[tuple[Path, str]] = []
    good_clean_imgs: list[tuple[Path, str]] = []

    for img_path in sorted(val_img_dir.glob("*.jpg"))[:120]:
        bgr, w, h = decode_image_bytes(img_path.read_bytes())
        res = detector.predict_image(bgr)
        assess = scorer.assess(res.detections, w, h)
        codes = {d["class_code"] for d in res.detections}
        if assess.condition_label == "Poor" and len(poor_imgs) < 2:
            poor_imgs.append((img_path, f"High-burden {','.join(sorted(codes))} damage corridor"))
        elif assess.condition_label == "Moderate" and len(moderate_imgs) < 2:
            moderate_imgs.append((img_path, f"Moderate {','.join(sorted(codes))} surface deterioration"))
        elif assess.condition_label == "Good" and res.detections and len(good_damaged_imgs) < 1:
            good_damaged_imgs.append((img_path, f"Minor localized {','.join(sorted(codes))} screening"))
        elif assess.condition_label == "Good" and not res.detections and len(good_clean_imgs) < 1:
            good_clean_imgs.append((img_path, "Intact road surface baseline check"))
        if len(poor_imgs) >= 2 and len(moderate_imgs) >= 2 and good_damaged_imgs and good_clean_imgs:
            break

    chosen = poor_imgs + moderate_imgs + good_damaged_imgs + good_clean_imgs
    return chosen[:6]


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed SQLite database with real validation-image detections.")
    parser.add_argument("--reset", action="store_true", help="Clear existing inspections before seeding.")
    args = parser.parse_args()

    init_db()
    if args.reset:
        with get_connection() as conn:
            conn.execute("DELETE FROM detections")
            conn.execute("DELETE FROM inspections")
        out_dir = resolve_project_path("reports/generated")
        for f in out_dir.glob("RG-SAMPLE-*"):
            f.unlink(missing_ok=True)
    elif len(list_inspections(limit=10)) >= 6:
        print("Database already contains >= 6 inspections; pass --reset to re-seed.")
        return

    cfg = load_config()
    detector = RoadDamageDetector()
    if not detector.is_ready():
        raise RuntimeError(detector.load_error or "Model weights not found.")
    scorer = RoadConditionScorer(cfg)

    sample_dir = PROJECT_ROOT / "data" / "sample_inputs"
    sample_dir.mkdir(parents=True, exist_ok=True)

    locations = [
        ("MAIT Rohini Sector-22, Delhi", 28.7196, 77.0661, "preset"),
        ("Connaught Place, New Delhi", 28.6315, 77.2167, "preset"),
        ("Outer Ring Road, Pitampura, Delhi", 28.6989, 77.1384, "preset"),
        ("NH-48 Gurugram Expressway", 28.4950, 77.0895, "preset"),
        ("EXIF Camera Capture — Rohini Sector-18", 28.7383, 77.1342, "exif"),
        ("Noida Sector 62 Arterial Road", 28.6279, 77.3649, "preset"),
    ]

    selected = _select_diverse_val_images(detector, scorer)
    for idx, (img_path, note) in enumerate(selected, start=1):
        loc_label, lat, lon, gps_src = locations[(idx - 1) % len(locations)]
        filename = img_path.name

        if gps_src == "exif":
            # Save a copy of this real RDD2022 validation image with embedded EXIF GPS for live demo
            exif_sample = sample_dir / "sample_exif_rohini_road.jpg"
            with Image.open(img_path) as im:
                im.save(exif_sample, format="JPEG", exif=_build_gps_exif(lat, lon), quality=95)
            raw_bytes = exif_sample.read_bytes()
            gps_info = extract_gps_from_bytes(raw_bytes)
            assert gps_info["found"], "Failed to embed verifiable EXIF GPS on sample demo image."
            filename = exif_sample.name
        else:
            raw_bytes = img_path.read_bytes()
            if idx <= 3:
                shutil.copy2(img_path, sample_dir / f"sample_road_{idx}_{img_path.name}")

        bgr, w, h = decode_image_bytes(raw_bytes)
        det_res = detector.predict_image(bgr)
        assess = scorer.assess(det_res.detections, w, h, frames_processed=1)

        code = f"RG-SAMPLE-00{idx}"
        annot_rel = f"reports/generated/{code}_annotated.png"
        save_image_bgr(det_res.annotated_bgr, resolve_project_path(annot_rel))

        insp_id, insp_code = create_inspection(
            source_type="image",
            source_filename=filename,
            image_width=w,
            image_height=h,
            frames_processed=1,
            detections=det_res.detections,
            damage_burden=assess.damage_burden,
            condition_score=assess.condition_score,
            condition_label=assess.condition_label,
            priority_level=assess.priority_level,
            latitude=lat,
            longitude=lon,
            gps_source=gps_src,
            location_label=loc_label,
            annotated_image_path=annot_rel,
            model_weights=det_res.model_weights,
            notes=note,
            inspection_code=code,
        )
        rec = get_inspection(insp_id)
        if rec:
            pdf_path = generate_inspection_pdf(rec)
            update_report_path(insp_id, f"reports/generated/{Path(pdf_path).name}")

        print(
            f"Seeded {insp_code}: {filename} | dets={assess.total_detections} "
            f"| score={assess.condition_score:.1f} ({assess.condition_label}) | gps={gps_src}"
        )


if __name__ == "__main__":
    main()
