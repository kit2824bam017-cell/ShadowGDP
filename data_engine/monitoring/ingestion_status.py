from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_engine.core.config import get_data_engine_settings


def load_recent_run_manifests(limit: int = 25) -> list[dict[str, Any]]:
    """Read local run manifests written by BaseConnector.report_status()."""
    settings = get_data_engine_settings()
    runs_dir = settings.storage_root_path / "manifests" / "runs"
    if not runs_dir.exists():
        return []
    files = sorted(runs_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    manifests: list[dict[str, Any]] = []
    for path in files[:limit]:
        try:
            manifests.append(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            continue
    return manifests
