from __future__ import annotations

import logging
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

# Ensure backend models are importable when data_engine runs standalone
REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models.geo import GeoUnit  # noqa: E402
from app.models.observation import DataQualityCheck, Observation  # noqa: E402
from app.models.source import (  # noqa: E402
    DataSource,
    IngestionError,
    IngestionRun,
    SourceRegistry,
    SourceSnapshot,
)
from data_engine.core.contracts import (  # noqa: E402
    IngestionResult,
    NormalizedObservation,
    QualityCheckRecord,
    RawAssetRecord,
    ValidationOutcome,
)
from data_engine.core.registry import SOURCE_DEFINITIONS  # noqa: E402
from data_engine.preprocessing.geography import CANONICAL_GEOS  # noqa: E402
from data_engine.validation.schemas import RecordValidationReport  # noqa: E402

logger = logging.getLogger(__name__)


class ProvenanceRepository:
    """Persists ingestion runs, raw snapshots, observations, quality checks, and errors."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def ensure_source_registered(self, source_code: str) -> DataSource:
        defn = SOURCE_DEFINITIONS[source_code]
        reg = self.db.scalar(
            select(SourceRegistry).where(SourceRegistry.source_code == source_code)
        )
        if reg and reg.source_id:
            source = self.db.get(DataSource, reg.source_id)
            if source is not None:
                return source

        source = self.db.scalar(
            select(DataSource).where(DataSource.name == defn.source_name)
        )
        if source is None:
            source = DataSource(
                name=defn.source_name,
                provider=defn.provider,
                source_url=defn.base_url,
                frequency=defn.expected_frequency,
                description=defn.description,
                license_info=defn.license_info,
            )
            self.db.add(source)
            self.db.flush()

        if reg is None:
            reg = SourceRegistry(
                source_id=source.id,
                source_code=defn.source_code,
                source_name=defn.source_name,
                provider=defn.provider,
                source_type=defn.source_type,
                base_url=defn.base_url,
                access_method=defn.access_method,
                expected_frequency=defn.expected_frequency,
                is_enabled=True,
                configuration={"datasets": list(defn.datasets)},
            )
            self.db.add(reg)
            self.db.flush()
        elif reg.source_id is None:
            reg.source_id = source.id
            self.db.flush()

        return source

    def ensure_geo_unit(
        self,
        geo_code: str,
        geo_name: str,
        geo_type: str,
    ) -> GeoUnit:
        existing = self.db.scalar(select(GeoUnit).where(GeoUnit.code == geo_code))
        if existing is not None:
            return existing

        parent_id: uuid.UUID | None = None
        for canonical in CANONICAL_GEOS.values():
            if canonical.geo_code == geo_code and canonical.parent_code:
                parent_geo = self.db.scalar(
                    select(GeoUnit).where(GeoUnit.code == canonical.parent_code)
                )
                if parent_geo is None:
                    parent_def = next(
                        (c for c in CANONICAL_GEOS.values() if c.geo_code == canonical.parent_code),
                        None,
                    )
                    if parent_def is not None:
                        parent_geo = self.ensure_geo_unit(
                            parent_def.geo_code, parent_def.geo_name, parent_def.geo_type
                        )
                if parent_geo is not None:
                    parent_id = parent_geo.id
                break

        unit = GeoUnit(
            name=geo_name,
            code=geo_code,
            geo_type=geo_type,
            parent_id=parent_id,
        )
        self.db.add(unit)
        self.db.flush()
        return unit

    def create_ingestion_run(
        self,
        source_id: uuid.UUID,
        dataset_code: str | None,
        trigger_type: str,
        processing_version: str,
        execution_metadata: dict[str, Any] | None = None,
    ) -> IngestionRun:
        run = IngestionRun(
            source_id=source_id,
            dataset_code=dataset_code,
            trigger_type=trigger_type,
            status="running",
            processing_version=processing_version,
            execution_metadata=execution_metadata or {},
        )
        self.db.add(run)
        self.db.flush()
        return run

    def upsert_snapshot(
        self,
        source_id: uuid.UUID,
        ingestion_id: uuid.UUID,
        asset: RawAssetRecord,
    ) -> SourceSnapshot:
        existing = self.db.scalar(
            select(SourceSnapshot).where(
                SourceSnapshot.source_id == source_id,
                SourceSnapshot.dataset_code == asset.dataset_code,
                SourceSnapshot.checksum_sha256 == asset.checksum_sha256,
            )
        )
        if existing is not None:
            return existing

        snapshot = SourceSnapshot(
            id=asset.snapshot_id,
            source_id=source_id,
            ingestion_id=ingestion_id,
            dataset_code=asset.dataset_code,
            source_url=asset.source_url,
            original_filename=asset.original_filename,
            storage_path=asset.storage_path,
            mime_type=asset.mime_type,
            file_size=asset.file_size,
            checksum_sha256=asset.checksum_sha256,
            publication_date=asset.publication_date,
            reference_period_start=asset.reference_period_start,
            reference_period_end=asset.reference_period_end,
            retrieved_at=asset.retrieved_at,
            vintage=asset.vintage,
            extra_metadata=asset.metadata,
        )
        self.db.add(snapshot)
        self.db.flush()
        return snapshot

    def persist_validated_observations(
        self,
        *,
        source_id: uuid.UUID,
        ingestion_id: uuid.UUID,
        snapshot_id: uuid.UUID | None,
        reports: list[RecordValidationReport],
    ) -> tuple[int, int]:
        """Persist ACCEPTED / ACCEPTED_WITH_WARNINGS observations idempotently.

        Returns `(inserted_count, duplicates_skipped)`.
        """
        inserted = 0
        duplicates_skipped = 0

        for report in reports:
            if report.outcome not in {
                ValidationOutcome.ACCEPTED,
                ValidationOutcome.ACCEPTED_WITH_WARNINGS,
            }:
                continue

            obs: NormalizedObservation = report.observation
            geo = self.ensure_geo_unit(obs.geo_code, obs.geo_name, obs.geo_type)

            existing_rows = self.db.scalars(
                select(Observation)
                .where(
                    Observation.geo_id == geo.id,
                    Observation.source_id == source_id,
                    Observation.dataset_code == obs.dataset_code,
                    Observation.metric == obs.metric,
                    Observation.period_start == obs.period_start,
                    Observation.period_end == obs.period_end,
                    Observation.dimension_key == obs.dimension_key,
                )
                .order_by(Observation.created_at.desc())
            ).all()

            exact_vintage_match = next(
                (r for r in existing_rows if r.vintage == obs.vintage), None
            )
            latest_match = existing_rows[0] if existing_rows else None

            vintage_to_store = obs.vintage
            revision_status = obs.revision_status

            if latest_match is not None:
                same_value = (
                    latest_match.value is None and obs.value is None
                ) or (
                    latest_match.value is not None
                    and obs.value is not None
                    and abs(latest_match.value - obs.value) < 1e-9
                )
                if same_value:
                    duplicates_skipped += 1
                    continue

                if exact_vintage_match is not None:
                    # Preserve revised value as a distinct timestamped vintage rather than overwriting
                    ts_tag = obs.retrieved_at.strftime("%Y%m%dT%H%M%SZ")
                    vintage_to_store = f"{obs.vintage}_rev_{ts_tag}"
                    if any(r.vintage == vintage_to_store for r in existing_rows):
                        vintage_to_store = f"{vintage_to_store}_{str(obs.id)[:6]}"
                    revision_status = "revised"

            row = Observation(
                id=uuid.uuid4() if exact_vintage_match is not None else obs.id,
                geo_id=geo.id,
                source_id=source_id,
                ingestion_id=ingestion_id,
                dataset_code=obs.dataset_code,
                metric=obs.metric,
                original_metric=obs.original_metric,
                period_start=obs.period_start,
                period_end=obs.period_end,
                period_frequency=obs.period_frequency,
                value=obs.value,
                original_value=obs.original_value,
                unit=obs.unit,
                original_unit=obs.original_unit,
                published_at=obs.published_at,
                retrieved_at=obs.retrieved_at,
                processed_at=obs.processed_at,
                vintage=vintage_to_store,
                revision_status=revision_status,
                quality_status=obs.quality_status.value,
                quality_score=obs.quality_score,
                source_reference=obs.source_reference,
                raw_asset_id=snapshot_id,
                processing_version=obs.processing_version,
                is_derived=obs.is_derived,
                dimension_key=obs.dimension_key,
                extra_metadata=obs.metadata,
            )
            self.db.add(row)
            self.db.flush()
            inserted += 1

            for check in report.checks:
                if check.status != "PASSED":
                    self.db.add(
                        DataQualityCheck(
                            ingestion_id=ingestion_id,
                            observation_id=row.id,
                            check_name=check.check_name,
                            status=check.status,
                            severity=check.severity,
                            expected_condition=check.expected_condition,
                            actual_result=check.actual_result,
                            details=check.details,
                        )
                    )

        return inserted, duplicates_skipped

    def record_quality_summary_checks(
        self,
        ingestion_id: uuid.UUID,
        checks: list[QualityCheckRecord],
    ) -> None:
        for check in checks:
            self.db.add(
                DataQualityCheck(
                    ingestion_id=ingestion_id,
                    observation_id=None,
                    check_name=check.check_name,
                    status=check.status,
                    severity=check.severity,
                    expected_condition=check.expected_condition,
                    actual_result=check.actual_result,
                    details=check.details,
                )
            )

    def record_error(
        self,
        ingestion_id: uuid.UUID,
        error_type: str,
        error_message: str,
        *,
        snapshot_id: uuid.UUID | None = None,
        record_reference: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.db.add(
            IngestionError(
                ingestion_id=ingestion_id,
                source_snapshot_id=snapshot_id,
                error_type=error_type,
                error_message=error_message,
                record_reference=record_reference,
                details=details or {},
            )
        )

    def finalize_ingestion_run(
        self,
        run: IngestionRun,
        result: IngestionResult,
    ) -> None:
        run.status = result.status
        run.completed_at = result.completed_at or datetime.now(timezone.utc)
        run.records_discovered = result.files_discovered
        run.records_downloaded = result.files_downloaded
        run.records_extracted = result.records_extracted
        run.records_accepted = result.records_accepted
        run.records_rejected = result.records_rejected
        run.records_quarantined = result.records_quarantined
        run.duplicates_skipped = result.duplicates_skipped
        run.warnings_count = result.warnings_count
        run.records_processed = result.records_accepted
        run.error_message = "; ".join(result.errors) if result.errors else None
        run.execution_metadata = {
            **(run.execution_metadata or {}),
            **result.metadata,
            "duration_seconds": result.duration_seconds,
            "coverage_start": result.coverage_start.isoformat() if result.coverage_start else None,
            "coverage_end": result.coverage_end.isoformat() if result.coverage_end else None,
        }
        self.db.flush()
