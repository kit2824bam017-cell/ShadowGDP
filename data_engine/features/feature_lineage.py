from __future__ import annotations

import json
import sys
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models.features import (  # noqa: E402
    FeatureDefinition,
    FeatureLineage,
    FeatureObservation,
    FeatureQualityCheck,
    GeospatialProcessingRun,
)
from app.models.geo import GeoUnit  # noqa: E402
from data_engine.core.config import DataEngineSettings, get_data_engine_settings  # noqa: E402
from data_engine.features.feature_registry import FEATURE_REGISTRY, FeatureDefinitionSpec  # noqa: E402
from data_engine.features.feature_validator import FeatureValidationReport  # noqa: E402


def _safe_uuid(value: str | None) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        return None


@dataclass
class GeneratedFeatureRecord:
    feature_code: str
    geo_code: str
    geo_name: str
    geo_type: str
    period_start: date
    period_end: date
    original_frequency: str
    aligned_period: str
    alignment_method: str
    alignment_version: str
    availability_status: str
    value: float | None
    unit: str
    coverage_percentage: float | None
    feature_version: str
    validation: FeatureValidationReport
    source_observation_ids: list[str] = field(default_factory=list)
    source_snapshot_ids: list[str] = field(default_factory=list)
    transformation: str = "identity"
    transformation_version: str = "1.0.0"
    input_quality_status: str = "ACCEPTED"
    metadata: dict[str, Any] = field(default_factory=dict)


class FeaturePersistenceManager:
    """Persists feature definitions, observations, lineage, and quality checks idempotently."""

    def __init__(
        self,
        settings: DataEngineSettings | None = None,
        db: Session | None = None,
    ) -> None:
        self.settings = settings or get_data_engine_settings()
        self.db = db
        self.features_dir = self.settings.storage_root_path / "processed" / "features"
        self.features_dir.mkdir(parents=True, exist_ok=True)

    def ensure_feature_definitions(self) -> dict[str, FeatureDefinition]:
        if self.db is None:
            return {}
        out: dict[str, FeatureDefinition] = {}
        for code, spec in FEATURE_REGISTRY.items():
            existing = self.db.scalar(
                select(FeatureDefinition).where(
                    FeatureDefinition.feature_code == code,
                    FeatureDefinition.version == spec.version,
                )
            )
            if existing is None:
                existing = FeatureDefinition(
                    feature_code=spec.feature_code,
                    name=spec.name,
                    description=spec.description,
                    source_dataset=spec.source_dataset,
                    source_indicator=spec.source_indicator,
                    unit=spec.unit,
                    spatial_resolution=spec.spatial_resolution,
                    temporal_resolution=spec.temporal_resolution,
                    aggregation_method=spec.aggregation_method,
                    transformation=spec.transformation,
                    version=spec.version,
                    configuration=spec.configuration,
                    is_active=spec.is_active,
                )
                self.db.add(existing)
                self.db.flush()
            out[code] = existing
        return out

    def persist_batch(
        self,
        *,
        run_type: str,
        source_dataset: str,
        records: list[GeneratedFeatureRecord],
        dry_run: bool = False,
    ) -> dict[str, Any]:
        run_id = uuid.uuid4()
        inserted = 0
        skipped_duplicates = 0
        warnings = 0
        failed = 0

        for r in records:
            if r.validation.quality_status == "WARNING":
                warnings += 1
            elif r.validation.quality_status == "FAIL":
                failed += 1

        if dry_run:
            return {
                "run_id": str(run_id),
                "dry_run": True,
                "generated": len(records),
                "inserted": 0,
                "duplicates_skipped": 0,
                "warnings": warnings,
                "failed": failed,
            }

        # Always write local processed feature artifact for offline/fast inspection
        out_path = self.features_dir / f"{run_type}_{source_dataset}.jsonl"
        existing_local: dict[tuple[Any, ...], dict[str, Any]] = {}
        if out_path.exists():
            for line in out_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    k = (
                        row["feature_code"],
                        row["geo_code"],
                        row["period_start"],
                        row["period_end"],
                        row["feature_version"],
                    )
                    existing_local[k] = row
                except Exception:
                    continue

        for rec in records:
            k = (
                rec.feature_code,
                rec.geo_code,
                rec.period_start.isoformat(),
                rec.period_end.isoformat(),
                rec.feature_version,
            )
            if k in existing_local:
                skipped_duplicates += 1
                continue
            obs_id = str(uuid.uuid4())
            existing_local[k] = {
                "id": obs_id,
                "processing_run_id": str(run_id),
                "feature_code": rec.feature_code,
                "geo_code": rec.geo_code,
                "geo_name": rec.geo_name,
                "geo_type": rec.geo_type,
                "period_start": rec.period_start.isoformat(),
                "period_end": rec.period_end.isoformat(),
                "original_frequency": rec.original_frequency,
                "aligned_period": rec.aligned_period,
                "alignment_method": rec.alignment_method,
                "alignment_version": rec.alignment_version,
                "availability_status": rec.availability_status,
                "value": rec.value,
                "unit": rec.unit,
                "quality_status": rec.validation.quality_status,
                "coverage_percentage": rec.coverage_percentage,
                "feature_version": rec.feature_version,
                "lineage": {
                    "source_observation_ids": rec.source_observation_ids,
                    "source_snapshot_ids": rec.source_snapshot_ids,
                    "transformation": rec.transformation,
                    "transformation_version": rec.transformation_version,
                    "input_quality_status": rec.input_quality_status,
                },
                "quality_checks": [
                    {
                        "check_name": c.check_name,
                        "status": c.status,
                        "severity": c.severity,
                        "actual_value": c.actual_value,
                        "expected_value": c.expected_value,
                        "message": c.message,
                    }
                    for c in rec.validation.checks
                ],
                "metadata": rec.metadata,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            inserted += 1

        with out_path.open("w", encoding="utf-8") as handle:
            for item in existing_local.values():
                handle.write(json.dumps(item) + "\n")

        # Save run manifest
        runs_dir = self.settings.storage_root_path / "manifests" / "geospatial_runs"
        runs_dir.mkdir(parents=True, exist_ok=True)
        run_summary = {
            "id": str(run_id),
            "processing_type": run_type,
            "source_dataset": source_dataset,
            "status": "completed",
            "metrics": {
                "generated": len(records),
                "inserted": inserted,
                "duplicates_skipped": skipped_duplicates,
                "warnings": warnings,
                "failed": failed,
            },
            "started_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        (runs_dir / f"{run_type}_{run_id}.json").write_text(
            json.dumps(run_summary, indent=2), encoding="utf-8"
        )

        # Persist to DB if SQLAlchemy session is provided
        if self.db is not None:
            defs = self.ensure_feature_definitions()
            db_run = GeospatialProcessingRun(
                id=run_id,
                processing_type=run_type,
                source_dataset=source_dataset,
                status="completed",
                metrics=run_summary["metrics"],
                completed_at=datetime.now(timezone.utc),
            )
            self.db.add(db_run)
            self.db.flush()

            db_inserted = 0
            db_dupes = 0
            for rec in records:
                f_def = defs.get(rec.feature_code)
                geo = self.db.scalar(select(GeoUnit).where(GeoUnit.code == rec.geo_code))
                if f_def is None or geo is None:
                    continue

                exists = self.db.scalar(
                    select(FeatureObservation).where(
                        FeatureObservation.feature_definition_id == f_def.id,
                        FeatureObservation.geo_unit_id == geo.id,
                        FeatureObservation.period_start == rec.period_start,
                        FeatureObservation.period_end == rec.period_end,
                        FeatureObservation.feature_version == rec.feature_version,
                    )
                )
                if exists is not None:
                    db_dupes += 1
                    continue

                f_obs = FeatureObservation(
                    feature_definition_id=f_def.id,
                    geo_unit_id=geo.id,
                    period_start=rec.period_start,
                    period_end=rec.period_end,
                    original_frequency=rec.original_frequency,
                    aligned_period=rec.aligned_period,
                    alignment_method=rec.alignment_method,
                    alignment_version=rec.alignment_version,
                    availability_status=rec.availability_status,
                    value=rec.value,
                    unit=rec.unit,
                    quality_status=rec.validation.quality_status,
                    coverage_percentage=rec.coverage_percentage,
                    processing_run_id=db_run.id,
                    feature_version=rec.feature_version,
                    extra_metadata=rec.metadata,
                )
                self.db.add(f_obs)
                self.db.flush()
                db_inserted += 1

                if rec.source_observation_ids or rec.source_snapshot_ids:
                    src_obs_id = (
                        _safe_uuid(rec.source_observation_ids[0])
                        if rec.source_observation_ids
                        else None
                    )
                    src_snap_id = (
                        _safe_uuid(rec.source_snapshot_ids[0])
                        if rec.source_snapshot_ids
                        else None
                    )
                    self.db.add(
                        FeatureLineage(
                            feature_observation_id=f_obs.id,
                            source_observation_id=src_obs_id,
                            source_snapshot_id=src_snap_id,
                            transformation=rec.transformation,
                            transformation_version=rec.transformation_version,
                            input_quality_status=rec.input_quality_status,
                            output_quality_status=rec.validation.quality_status,
                            extra_metadata={
                                "source_dataset": source_dataset,
                                "all_source_observation_ids": rec.source_observation_ids,
                                "source_snapshot_ids": rec.source_snapshot_ids,
                                "transformation_steps": [
                                    "align_temporal",
                                    rec.transformation,
                                    "validate_quality",
                                ],
                            },
                        )
                    )

                for chk in rec.validation.checks:
                    if chk.status != "PASS":
                        self.db.add(
                            FeatureQualityCheck(
                                feature_observation_id=f_obs.id,
                                geospatial_run_id=db_run.id,
                                geo_unit_id=geo.id,
                                check_name=chk.check_name,
                                status=chk.status,
                                severity=chk.severity,
                                actual_value=chk.actual_value,
                                expected_value=chk.expected_value,
                                message=chk.message,
                            )
                        )
            self.db.commit()
            return {
                "run_id": str(run_id),
                "dry_run": False,
                "generated": len(records),
                "inserted": db_inserted,
                "duplicates_skipped": db_dupes,
                "warnings": warnings,
                "failed": failed,
            }

        return {
            "run_id": str(run_id),
            "dry_run": False,
            "generated": len(records),
            "inserted": inserted,
            "duplicates_skipped": skipped_duplicates,
            "warnings": warnings,
            "failed": failed,
        }
