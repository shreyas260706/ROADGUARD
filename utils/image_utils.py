"""Image encoding, saving, and color conversion utilities."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def bgr_to_rgb(image_bgr: np.ndarray) -> np.ndarray:
    """Convert OpenCV BGR image array to RGB."""
    return cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)


def rgb_to_bgr(image_rgb: np.ndarray) -> np.ndarray:
    """Convert RGB image array to OpenCV BGR."""
    return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)


def encode_image_png_bytes(image_bgr: np.ndarray) -> bytes:
    """Encode an OpenCV BGR image as PNG bytes for download or display."""
    ok, buf = cv2.imencode(".png", image_bgr)
    if not ok:
        raise ValueError("Failed to encode image as PNG.")
    return buf.tobytes()


def save_image_bgr(image_bgr: np.ndarray, destination: str | Path) -> Path:
    """Persist an OpenCV BGR image to disk."""
    dest = Path(destination)
    dest.parent.mkdir(parents=True, exist_ok=True)
    ok = cv2.imwrite(str(dest), image_bgr)
    if not ok:
        raise IOError(f"Could not write image to {dest}")
    return dest


def pil_to_bgr(pil_image: Image.Image) -> np.ndarray:
    """Convert a PIL Image to an OpenCV BGR ndarray."""
    rgb = pil_image.convert("RGB")
    arr = np.array(rgb)
    return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


def bgr_to_pil(image_bgr: np.ndarray) -> Image.Image:
    """Convert an OpenCV BGR ndarray to a PIL RGB Image."""
    return Image.fromarray(bgr_to_rgb(image_bgr))


def bgr_to_png_stream(image_bgr: np.ndarray) -> BytesIO:
    """Return an in-memory PNG BytesIO stream for ReportLab or Streamlit."""
    return BytesIO(encode_image_png_bytes(image_bgr))
