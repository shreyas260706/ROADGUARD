"""Input validation and EXIF-safe image loading for ROADGUARD AI."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from utils.helpers import load_config


def validate_upload_file(
    filename: str,
    size_bytes: int,
    *,
    kind: str,
    config: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    """Validate uploaded filename extension and size against config limits."""
    cfg = config or load_config()
    upload_cfg = cfg.get("upload", {})

    if not filename:
        return False, "No filename provided."
    if size_bytes <= 0:
        return False, "Uploaded file is empty (0 bytes)."

    ext = Path(filename).suffix.lower().lstrip(".")
    if kind == "image":
        allowed = [e.lower() for e in upload_cfg.get("allowed_image_extensions", ["jpg", "jpeg", "png", "webp"])]
        max_mb = float(upload_cfg.get("max_image_mb", 25))
    elif kind == "video":
        allowed = [e.lower() for e in upload_cfg.get("allowed_video_extensions", ["mp4", "avi", "mov", "mkv"])]
        max_mb = float(upload_cfg.get("max_video_mb", 150))
    else:
        return False, f"Unsupported upload kind: {kind}"

    if ext not in allowed:
        return False, f"Unsupported {kind} format '.{ext}'. Allowed: {', '.join(allowed)}."

    max_bytes = max_mb * 1024 * 1024
    if size_bytes > max_bytes:
        actual_mb = size_bytes / (1024 * 1024)
        return False, f"File size ({actual_mb:.1f} MB) exceeds the {max_mb:.0f} MB limit."

    return True, "OK"


def decode_image_bytes(image_bytes: bytes) -> tuple[np.ndarray, int, int]:
    """Decode raw image bytes into an EXIF-oriented OpenCV BGR ndarray."""
    try:
        with Image.open(BytesIO(image_bytes)) as img:
            oriented = ImageOps.exif_transpose(img).convert("RGB")
            arr_rgb = np.array(oriented)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError(f"Could not decode image file: {exc}") from exc

    bgr = cv2.cvtColor(arr_rgb, cv2.COLOR_RGB2BGR)
    height, width = bgr.shape[:2]
    if height == 0 or width == 0:
        raise ValueError("Decoded image has zero width or height.")
    return bgr, width, height
