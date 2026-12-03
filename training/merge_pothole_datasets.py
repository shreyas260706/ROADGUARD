"""Merge RDD2022 India YOLO dataset with Kaggle PASCAL VOC close-up pothole annotations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import shutil
import xml.etree.ElementTree as ET

import pandas as pd
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
POTHOLE_CLASS_ID = 3  # D40 in training/road_damage_merged.yaml


def _convert_voc_pothole_xml(xml_path: Path, img_w: int, img_h: int) -> list[str]:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    size_node = root.find("size")
    if size_node is not None:
        wt = size_node.findtext("width")
        ht = size_node.findtext("height")
        if wt and ht and int(float(wt)) > 0 and int(float(ht)) > 0:
            img_w = int(float(wt))
            img_h = int(float(ht))

    lines: list[str] = []
    for obj in root.findall("object"):
        name = (obj.findtext("name") or "").strip().lower()
        if name != "pothole":
            continue
        bnd = obj.find("bndbox")
        if bnd is None:
            continue
        xmin = max(0.0, min(float(img_w), float(bnd.findtext("xmin", "0"))))
        ymin = max(0.0, min(float(img_h), float(bnd.findtext("ymin", "0"))))
        xmax = max(0.0, min(float(img_w), float(bnd.findtext("xmax", "0"))))
        ymax = max(0.0, min(float(img_h), float(bnd.findtext("ymax", "0"))))
        bw, bh = xmax - xmin, ymax - ymin
        if bw <= 1.0 or bh <= 1.0:
            continue
        cx = (xmin + xmax) / 2.0 / img_w
        cy = (ymin + ymax) / 2.0 / img_h
        nw = bw / img_w
        nh = bh / img_h
        lines.append(f"{POTHOLE_CLASS_ID} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge RDD2022 India + Kaggle annotated potholes.")
    parser.add_argument("--rdd-dir", type=Path, default=PROJECT_ROOT / "data" / "yolo_india")
    parser.add_argument(
        "--voc-pothole-dir",
        type=Path,
        default=PROJECT_ROOT / "data" / "raw" / "kaggle" / "datasets" / "andrewmvd" / "pothole-detection" / "versions" / "1",
    )
    parser.add_argument(
        "--clean-road-dir",
        type=Path,
        default=PROJECT_ROOT / "data" / "raw" / "kaggle" / "datasets" / "srajanchourasia" / "pothole-dataset" / "versions" / "2",
    )
    parser.add_argument("--clean-negatives", type=int, default=120)
    parser.add_argument("--out-dir", type=Path, default=PROJECT_ROOT / "data" / "yolo_merged")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if not args.rdd_dir.exists():
        raise FileNotFoundError(f"RDD2022 YOLO directory missing: {args.rdd_dir}")
    if not args.voc_pothole_dir.exists():
        raise FileNotFoundError(f"Kaggle VOC pothole directory missing: {args.voc_pothole_dir}")

    if args.out_dir.exists():
        shutil.rmtree(args.out_dir)

    for split in ("train", "val"):
        (args.out_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (args.out_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

        src_img_dir = args.rdd_dir / "images" / split
        src_lbl_dir = args.rdd_dir / "labels" / split
        for img_p in src_img_dir.iterdir():
            if img_p.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            shutil.copy2(img_p, args.out_dir / "images" / split / img_p.name)
            lbl_p = src_lbl_dir / f"{img_p.stem}.txt"
            if lbl_p.exists():
                shutil.copy2(lbl_p, args.out_dir / "labels" / split / lbl_p.name)

    # Convert and merge Kaggle VOC annotated close-up potholes (mapped to D40 = class 3)
    xmls = sorted((args.voc_pothole_dir / "annotations").glob("*.xml"))
    voc_records: list[tuple[Path, list[str]]] = []
    pothole_boxes_added = 0
    for xml_p in xmls:
        tree = ET.parse(xml_p)
        fname = tree.getroot().findtext("filename", "")
        img_p = args.voc_pothole_dir / "images" / fname
        if not img_p.exists():
            continue
        with Image.open(img_p) as im:
            w, h = im.size
        lines = _convert_voc_pothole_xml(xml_p, w, h)
        if lines:
            voc_records.append((img_p, lines))
            pothole_boxes_added += len(lines)

    rng = random.Random(args.seed)
    rng.shuffle(voc_records)
    val_n = int(round(len(voc_records) * 0.2))
    voc_splits = {"val": voc_records[:val_n], "train": voc_records[val_n:]}

    for split, items in voc_splits.items():
        for img_p, lines in items:
            out_img = args.out_dir / "images" / split / f"kagvoc_{img_p.stem}.jpg"
            out_lbl = args.out_dir / "labels" / split / f"kagvoc_{img_p.stem}.txt"
            with Image.open(img_p) as im:
                im.convert("RGB").save(out_img, format="JPEG", quality=95)
            out_lbl.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Optionally add verified Pothole=0 clean close-up pavement images as negative samples
    clean_added = {"train": 0, "val": 0}
    csv_path = args.clean_road_dir / "Dataset_Info.csv"
    clean_img_root = args.clean_road_dir / "Unified Dataset" / "Unified Dataset"
    if csv_path.exists() and clean_img_root.exists() and args.clean_negatives > 0:
        df = pd.read_csv(csv_path)
        clean_ids = df[df["Pothole"] == 0]["Image ID"].astype(str).tolist()
        rng.shuffle(clean_ids)
        chosen_clean: list[Path] = []
        for img_id in clean_ids:
            cand = clean_img_root / f"{img_id}.jpg"
            if cand.exists():
                chosen_clean.append(cand)
            if len(chosen_clean) >= args.clean_negatives:
                break
        c_val = int(round(len(chosen_clean) * 0.2))
        for split, subset in (("val", chosen_clean[:c_val]), ("train", chosen_clean[c_val:])):
            for src_p in subset:
                dst_img = args.out_dir / "images" / split / f"kagclean_{src_p.name}"
                dst_lbl = args.out_dir / "labels" / split / f"kagclean_{src_p.stem}.txt"
                shutil.copy2(src_p, dst_img)
                dst_lbl.write_text("", encoding="utf-8")
                clean_added[split] += 1

    train_total = len(list((args.out_dir / "images" / "train").iterdir()))
    val_total = len(list((args.out_dir / "images" / "val").iterdir()))
    summary = {
        "base_rdd2022_train": 2965,
        "base_rdd2022_val": 741,
        "kaggle_voc_pothole_images": len(voc_records),
        "kaggle_voc_pothole_boxes_d40": pothole_boxes_added,
        "kaggle_clean_negative_images": sum(clean_added.values()),
        "merged_train_total": train_total,
        "merged_val_total": val_total,
    }
    (args.out_dir / "merge_stats.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
