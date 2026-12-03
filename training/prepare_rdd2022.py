"""Download, inspect, and convert RDD2022 India subset (PASCAL VOC XML -> YOLO format)."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import random
import shutil
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image
from remotezip import RemoteZip

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIGSHARE_ARCHIVE_URL = "https://ndownloader.figshare.com/files/38030910"
INDIA_ZIP_MEMBER = "RDD2022/India.zip"

CLASS_TO_ID = {
    "D00": 0,  # Longitudinal Crack
    "D10": 1,  # Transverse Crack
    "D20": 2,  # Alligator Crack
    "D40": 3,  # Pothole
}


def download_india_zip(raw_dir: Path) -> Path:
    """Fetch only RDD2022/India.zip from Figshare using HTTP Range requests."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / "India.zip"
    if zip_path.exists() and zip_path.stat().st_size > 400_000_000:
        print(f"Using existing {zip_path} ({zip_path.stat().st_size / (1024**2):.1f} MB)")
        return zip_path

    print(f"Streaming {INDIA_ZIP_MEMBER} from Figshare via HTTP Range...")
    with RemoteZip(FIGSHARE_ARCHIVE_URL) as rz:
        info = rz.getinfo(INDIA_ZIP_MEMBER)
        print(f"Found {info.filename} ({info.file_size / (1024**2):.2f} MB uncompressed)")
        with rz.open(INDIA_ZIP_MEMBER) as src, zip_path.open("wb") as dst:
            shutil.copyfileobj(src, dst, length=1024 * 1024)
    print(f"Saved {zip_path} ({zip_path.stat().st_size / (1024**2):.2f} MB)")
    return zip_path


def extract_india_zip(zip_path: Path, extract_dir: Path) -> Path:
    """Extract India.zip into extract_dir if not already extracted."""
    india_root = extract_dir / "India"
    train_imgs = india_root / "train" / "images"
    if train_imgs.exists() and any(train_imgs.iterdir()):
        print(f"India dataset already extracted at {india_root}")
        return india_root

    print(f"Extracting {zip_path} -> {extract_dir}...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)
    if not india_root.exists():
        raise FileNotFoundError(f"Expected extracted directory at {india_root}")
    return india_root


def convert_voc_xml_to_yolo(
    xml_path: Path,
    img_width: int,
    img_height: int,
) -> tuple[list[str], Counter[str]]:
    """Parse PASCAL VOC XML and return YOLO label lines plus raw class counts."""
    tree = ET.parse(xml_path)
    root = tree.getroot()

    raw_counts: Counter[str] = Counter()
    yolo_lines: list[str] = []

    size_node = root.find("size")
    if size_node is not None:
        w_text = size_node.findtext("width")
        h_text = size_node.findtext("height")
        if w_text and h_text and int(float(w_text)) > 0 and int(float(h_text)) > 0:
            img_width = int(float(w_text))
            img_height = int(float(h_text))

    for obj in root.findall("object"):
        name = (obj.findtext("name") or "").strip()
        raw_counts[name] += 1
        if name not in CLASS_TO_ID:
            continue

        bndbox = obj.find("bndbox")
        if bndbox is None:
            continue
        try:
            xmin = float(bndbox.findtext("xmin", "0"))
            ymin = float(bndbox.findtext("ymin", "0"))
            xmax = float(bndbox.findtext("xmax", "0"))
            ymax = float(bndbox.findtext("ymax", "0"))
        except ValueError:
            continue

        xmin = max(0.0, min(float(img_width), xmin))
        ymin = max(0.0, min(float(img_height), ymin))
        xmax = max(0.0, min(float(img_width), xmax))
        ymax = max(0.0, min(float(img_height), ymax))

        bw = xmax - xmin
        bh = ymax - ymin
        if bw <= 1.0 or bh <= 1.0:
            continue

        cx = (xmin + xmax) / 2.0 / img_width
        cy = (ymin + ymax) / 2.0 / img_height
        nw = bw / img_width
        nh = bh / img_height

        cls_id = CLASS_TO_ID[name]
        yolo_lines.append(f"{cls_id} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")

    return yolo_lines, raw_counts


def prepare_yolo_dataset(
    india_root: Path,
    yolo_dir: Path,
    *,
    val_ratio: float = 0.2,
    max_negative_ratio: float = 0.15,
    seed: int = 42,
) -> dict:
    """Inspect annotations, convert XML -> YOLO txt, and build balanced train/val splits."""
    img_dir = india_root / "train" / "images"
    xml_dir = india_root / "train" / "annotations" / "xmls"

    image_files = sorted(
        [p for p in img_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
    )
    if not image_files:
        raise FileNotFoundError(f"No training images found in {img_dir}")

    raw_class_counts: Counter[str] = Counter()
    kept_class_counts: Counter[str] = Counter()
    missing_xml_count = 0
    positive_records: list[tuple[Path, list[str]]] = []
    negative_records: list[tuple[Path, list[str]]] = []

    for img_path in image_files:
        xml_path = xml_dir / f"{img_path.stem}.xml"
        if not xml_path.exists():
            missing_xml_count += 1
            continue

        with Image.open(img_path) as im:
            w, h = im.size

        lines, raw_c = convert_voc_xml_to_yolo(xml_path, w, h)
        raw_class_counts.update(raw_c)
        if lines:
            positive_records.append((img_path, lines))
            for ln in lines:
                cid = int(ln.split()[0])
                code = [k for k, v in CLASS_TO_ID.items() if v == cid][0]
                kept_class_counts[code] += 1
        else:
            negative_records.append((img_path, lines))

    rng = random.Random(seed)
    rng.shuffle(positive_records)
    rng.shuffle(negative_records)

    if max_negative_ratio >= 0:
        max_neg = int(round(len(positive_records) * max_negative_ratio))
        kept_negatives = negative_records[:max_neg]
    else:
        kept_negatives = negative_records

    records = positive_records + kept_negatives
    rng.shuffle(records)

    val_count = int(round(len(records) * val_ratio))
    val_records = records[:val_count]
    train_records = records[val_count:]

    if yolo_dir.exists():
        shutil.rmtree(yolo_dir)
    for split in ("train", "val"):
        (yolo_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (yolo_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

    def _write_split(split_name: str, items: list[tuple[Path, list[str]]]) -> None:
        for img_path, lines in items:
            dst_img = yolo_dir / "images" / split_name / img_path.name
            dst_lbl = yolo_dir / "labels" / split_name / f"{img_path.stem}.txt"
            shutil.copy2(img_path, dst_img)
            dst_lbl.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    _write_split("train", train_records)
    _write_split("val", val_records)

    test_img_dir = india_root / "test" / "images"
    test_count = len(list(test_img_dir.iterdir())) if test_img_dir.exists() else 0

    stats = {
        "subset": "RDD2022_India",
        "license": "CC BY 4.0",
        "source_doi": "https://doi.org/10.6084/m9.figshare.21431547.v1",
        "total_train_images_found": len(image_files),
        "missing_xml_count": missing_xml_count,
        "positive_images": len(positive_records),
        "total_negative_images_available": len(negative_records),
        "kept_negative_images": len(kept_negatives),
        "converted_images_total": len(records),
        "train_split_count": len(train_records),
        "val_split_count": len(val_records),
        "unlabeled_test_images_count": test_count,
        "raw_annotation_class_counts": dict(raw_class_counts),
        "kept_target_class_counts": dict(kept_class_counts),
        "class_mapping": CLASS_TO_ID,
    }

    stats_path = yolo_dir / "dataset_stats.json"
    stats_path.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare RDD2022 India subset in YOLO format.")
    parser.add_argument("--raw-dir", type=Path, default=PROJECT_ROOT / "data" / "raw")
    parser.add_argument("--yolo-dir", type=Path, default=PROJECT_ROOT / "data" / "yolo_india")
    parser.add_argument("--val-ratio", type=float, default=0.2)
    parser.add_argument("--max-negative-ratio", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    zip_path = download_india_zip(args.raw_dir)
    india_root = extract_india_zip(zip_path, args.raw_dir)
    prepare_yolo_dataset(
        india_root,
        args.yolo_dir,
        val_ratio=args.val_ratio,
        max_negative_ratio=args.max_negative_ratio,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
