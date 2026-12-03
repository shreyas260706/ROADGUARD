"""Shared configuration and path helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import uuid

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load YAML configuration for ROADGUARD AI."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def resolve_project_path(rel_or_abs: str | Path) -> Path:
    """Resolve a path relative to the project root."""
    path = Path(rel_or_abs)
    return path if path.is_absolute() else PROJECT_ROOT / path


def generate_inspection_code() -> str:
    """Generate a readable unique inspection identifier."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    suffix = uuid.uuid4().hex[:5].upper()
    return f"RG-{stamp}-{suffix}"


def utc_now_iso() -> str:
    """Return current UTC timestamp formatted cleanly for display and storage."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
