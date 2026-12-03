"""Train YOLOv8n on the prepared RDD2022 India dataset."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil

import torch
from ultralytics import YOLO

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def select_device(requested: str | None = None) -> str:
    """Pick the best available compute device (explicit, CUDA, MPS, or CPU)."""
    if requested:
        return requested
    if torch.cuda.is_available():
        return "0"
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def main() -> None:
    parser = argparse.ArgumentParser(description="Train YOLOv8n on RDD2022 India.")
    parser.add_argument("--data", type=Path, default=PROJECT_ROOT / "training" / "road_damage.yaml")
    parser.add_argument("--weights", type=str, default="yolov8n.pt")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--device", type=str, default=None)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--name", type=str, default="yolov8n_rdd2022_india")
    parser.add_argument("--lr0", type=float, default=None, help="Optional initial learning rate override.")
    parser.add_argument("--resume", action="store_true", help="Resume training from last.pt checkpoint.")
    args = parser.parse_args()

    device = select_device(args.device)
    print(f"Training YOLOv8n on device='{device}' | epochs={args.epochs} | imgsz={args.imgsz} | batch={args.batch}")

    if args.resume:
        ckpt = PROJECT_ROOT / "training" / "runs" / args.name / "weights" / "last.pt"
        if not ckpt.exists():
            raise FileNotFoundError(f"Cannot resume: checkpoint not found at {ckpt}")
        print(f"Resuming from checkpoint: {ckpt}")
        model = YOLO(str(ckpt))
        results = model.train(resume=True, device=device)
    else:
        model = YOLO(args.weights)
        train_kwargs = {
            "data": str(args.data),
            "epochs": args.epochs,
            "imgsz": args.imgsz,
            "batch": args.batch,
            "patience": args.patience,
            "device": device,
            "workers": args.workers,
            "project": str(PROJECT_ROOT / "training" / "runs"),
            "name": args.name,
            "exist_ok": True,
            "save_period": 10,
            "plots": True,
        }
        if args.lr0 is not None:
            train_kwargs["optimizer"] = "AdamW"
            train_kwargs["lr0"] = args.lr0
        results = model.train(**train_kwargs)

    save_dir = Path(results.save_dir)
    best_src = save_dir / "weights" / "best.pt"
    best_dst = PROJECT_ROOT / "models" / "best.pt"
    if best_src.exists():
        best_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best_src, best_dst)
        print(f"Copied best weights -> {best_dst} ({best_dst.stat().st_size / (1024**2):.2f} MB)")
    else:
        print(f"Warning: {best_src} was not found after training.")


if __name__ == "__main__":
    main()
