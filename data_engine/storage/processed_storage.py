from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from data_engine.core.contracts import (
    IngestionResult,
    NormalizedObservation,
    QualityCheckRecord,
)
from data_engine.storage.raw_storage import sanitize_filename


class ProcessedStorage:
    """Stores normalized records, run summaries, and quarantined records locally."""

    def __init__(self, storage_root: Path) -> None:
        self.storage_root = storage_root.resolve()
        self.processed_root = self.storage_root / "processed"
        self.quarantine_root = self.storage_root / "quarantine"
        self.manifests_root = self.storage_root / "manifests"
        self.processed_root.mkdir(parents=True, exist_ok=True)
        self.quarantine_root.mkdir(parents=True, exist_ok=True)
        self.manifests_root.mkdir(parents=True, exist_ok=True)

    def save_accepted_observations(
        self,
        source_code: str,
        dataset_code: str,
        run_id: str,
        observations: list[NormalizedObservation],
    ) -> Path | None:
        if not observations:
            return None
        target_dir = self.processed_root / sanitize_filename(source_code)
        target_dir.mkdir(parents=True, exist_ok=True)
        out_path = target_dir / f"{sanitize_filename(dataset_code)}_{run_id}.jsonl"
        with out_path.open("w", encoding="utf-8") as handle:
            for obs in observations:
                handle.write(obs.model_dump_json() + "\n")
        return out_path

    def save_quarantined_records(
        self,
        source_code: str,
        dataset_code: str,
        run_id: str,
        quarantined: list[dict[str, Any]],
    ) -> Path | None:
        if not quarantined:
            return None
        target_dir = self.quarantine_root / sanitize_filename(source_code)
        target_dir.mkdir(parents=True, exist_ok=True)
        out_path = target_dir / f"{sanitize_filename(dataset_code)}_{run_id}.json"
        out_path.write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "source_code": source_code,
                    "dataset_code": dataset_code,
                    "recorded_at": datetime.now(timezone.utc).isoformat(),
                    "records": quarantined,
                },
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )
        return out_path

    def save_run_manifest(
        self,
        result: IngestionResult,
        checks: list[QualityCheckRecord] | None = None,
    ) -> Path:
        runs_dir = self.manifests_root / "runs"
        runs_dir.mkdir(parents=True, exist_ok=True)
        out_path = runs_dir / f"{result.source_code}_{result.ingestion_run_id}.json"
        payload = {
            "result": result.model_dump(mode="json"),
            "quality_checks": [c.model_dump(mode="json") for c in (checks or [])],
        }
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return out_path
