"""Model evaluation metric loading and formatting utilities."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from utils.helpers import resolve_project_path


def load_model_metadata(config_path: str | Path = "models/model_config.yaml") -> dict[str, Any]:
    """Load recorded model training and evaluation metadata if available."""
    resolved = resolve_project_path(config_path)
    if not resolved.exists():
        return {}
    with resolved.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_training_results_csv(csv_path: str | Path) -> pd.DataFrame | None:
    """Load Ultralytics results.csv and strip column whitespace."""
    resolved = resolve_project_path(csv_path)
    if not resolved.exists():
        return None
    df = pd.read_csv(resolved)
    df.columns = [c.strip() for c in df.columns]
    return df
