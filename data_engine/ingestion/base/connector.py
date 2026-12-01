from __future__ import annotations

import logging
import time
import uuid
from abc import ABC, abstractmethod
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from data_engine.core.config import DataEngineSettings, get_data_engine_settings
from data_engine.core.contracts import (
    DiscoveredAsset,
    ExecutionMode,
    IngestionResult,
    NormalizedObservation,
    QualityCheckRecord,
    RawAssetRecord,
    ValidationOutcome,
)
from data_engine.core.exceptions import AuthenticationError, ConfigurationError, DataEngineError
from data_engine.core.logging import get_ingestion_logger, log_stage
from data_engine.ingestion.base.provenance import ProvenanceRepository
from data_engine.storage.processed_storage import ProcessedStorage
from data_engine.storage.raw_storage import LocalRawStorage
from data_engine.validation.schemas import RecordValidationReport
from data_engine.validation.validation_engine import ValidationEngine


class BaseConnector(ABC):
    """9-stage standardized ingestion contract for all SHADOWGDP data sources."""

    source_code: str

    def __init__(
        self,
        settings: DataEngineSettings | None = None,
        db: Session | None = None,
    ) -> None:
        self.settings = settings or get_data_engine_settings()
        self.db = db
        self.logger = get_ingestion_logger(f"data_engine.{self.source_code}")
        self.raw_storage = LocalRawStorage(self.settings.storage_root_path)
        self.processed_storage = ProcessedStorage(self.settings.storage_root_path)
        self.validation_engine = ValidationEngine()

    @abstractmethod
    def validate_configuration(self) -> None:
        """Validate connector settings, credentials, and feature flags."""

    @abstractmethod
    def discover_available_data(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        dataset_code: str | None = None,
        limit: int | None = None,
    ) -> list[DiscoveredAsset]:
        """Discover remote assets or dataset queries available for acquisition."""

    @abstractmethod
    def fetch(self, asset: DiscoveredAsset) -> tuple[bytes, str | None]:
        """Retrieve raw bytes and MIME type for a single discovered asset."""

    @abstractmethod
    def extract(
        self, raw_bytes: bytes, asset: RawAssetRecord
    ) -> list[dict[str, Any]]:
        """Parse raw bytes into intermediate dictionaries."""

    @abstractmethod
    def normalize(
        self, extracted: list[dict[str, Any]], asset: RawAssetRecord
    ) -> list[NormalizedObservation]:
        """Normalize extracted dictionaries into unified observations."""

    def preserve_raw(
        self, raw_bytes: bytes, asset: DiscoveredAsset
    ) -> RawAssetRecord:
        return self.raw_storage.save_raw(
            source_code=self.source_code,
            dataset_code=asset.dataset_code,
            filename=asset.filename,
            content=raw_bytes,
            source_url=asset.source_url,
            mime_type=asset.mime_type,
            publication_date=asset.publication_date,
            reference_period_start=asset.reference_period_start,
            reference_period_end=asset.reference_period_end,
            vintage=asset.vintage,
            metadata=asset.metadata,
        )

    def validate(
        self, observations: list[NormalizedObservation]
    ) -> list[RecordValidationReport]:
        return self.validation_engine.validate_batch(observations)

    def persist(
        self,
        *,
        run_id: uuid.UUID,
        dataset_code: str,
        asset: RawAssetRecord,
        reports: list[RecordValidationReport],
        repo: ProvenanceRepository | None,
        source_id: uuid.UUID | None,
    ) -> dict[str, int]:
        accepted = [
            r.observation
            for r in reports
            if r.outcome
            in {ValidationOutcome.ACCEPTED, ValidationOutcome.ACCEPTED_WITH_WARNINGS}
        ]
        quarantined = [
            {
                "observation": r.observation.model_dump(mode="json"),
                "messages": r.messages,
            }
            for r in reports
            if r.outcome == ValidationOutcome.QUARANTINED
        ]
        rejected = [r for r in reports if r.outcome == ValidationOutcome.REJECTED]
        warnings = sum(
            1 for r in reports if r.outcome == ValidationOutcome.ACCEPTED_WITH_WARNINGS
        )

        self.processed_storage.save_accepted_observations(
            self.source_code, dataset_code, str(run_id), accepted
        )
        self.processed_storage.save_quarantined_records(
            self.source_code, dataset_code, str(run_id), quarantined
        )

        duplicates_skipped = 0
        db_inserted = len(accepted)
        if repo is not None and source_id is not None:
            snapshot = repo.upsert_snapshot(source_id, run_id, asset)
            db_inserted, duplicates_skipped = repo.persist_validated_observations(
                source_id=source_id,
                ingestion_id=run_id,
                snapshot_id=snapshot.id,
                reports=reports,
            )

        return {
            "accepted": db_inserted if repo is not None else len(accepted),
            "quarantined": len(quarantined),
            "rejected": len(rejected),
            "duplicates": duplicates_skipped,
            "warnings": warnings,
        }

    def report_status(
        self,
        result: IngestionResult,
        checks: list[QualityCheckRecord] | None = None,
    ) -> IngestionResult:
        self.processed_storage.save_run_manifest(result, checks=checks)
        return result

    def run(
        self,
        *,
        mode: ExecutionMode = ExecutionMode.MANUAL,
        start_date: date | None = None,
        end_date: date | None = None,
        dataset_code: str | None = None,
        limit: int | None = None,
    ) -> IngestionResult:
        """Execute the full 9-stage ingestion pipeline cleanly and idempotently."""
        t0 = time.perf_counter()
        result = IngestionResult(
            source_code=self.source_code,
            dataset_code=dataset_code,
            execution_mode=mode,
        )

        repo: ProvenanceRepository | None = (
            ProvenanceRepository(self.db) if self.db is not None else None
        )
        source_id: uuid.UUID | None = None
        db_run = None

        if repo is not None:
            source_row = repo.ensure_source_registered(self.source_code)
            source_id = source_row.id
            db_run = repo.create_ingestion_run(
                source_id=source_id,
                dataset_code=dataset_code,
                trigger_type=mode.value,
                processing_version=self.settings.processing_version,
            )
            result.ingestion_run_id = db_run.id

        all_checks: list[QualityCheckRecord] = []

        try:
            self.validate_configuration()
            log_stage(
                self.logger,
                logging.INFO,
                "Starting ingestion discovery",
                source=self.source_code,
                dataset=dataset_code or "all",
                run_id=result.ingestion_run_id,
            )
            assets = self.discover_available_data(
                start_date=start_date,
                end_date=end_date,
                dataset_code=dataset_code,
                limit=limit,
            )
            result.files_discovered = len(assets)

            period_starts: list[date] = []
            period_ends: list[date] = []

            for asset in assets:
                try:
                    raw_bytes, detected_mime = self.fetch(asset)
                    if detected_mime and not asset.mime_type:
                        asset = asset.model_copy(update={"mime_type": detected_mime})
                    raw_record = self.preserve_raw(raw_bytes, asset)
                    if not raw_record.already_existed:
                        result.files_downloaded += 1
                    result.snapshots.append(raw_record)

                    extracted = self.extract(raw_bytes, raw_record)
                    result.records_extracted += len(extracted)

                    normalized = self.normalize(extracted, raw_record)
                    reports = self.validate(normalized)
                    for r in reports:
                        all_checks.extend(r.checks)
                        if r.observation.period_start:
                            period_starts.append(r.observation.period_start)
                        if r.observation.period_end:
                            period_ends.append(r.observation.period_end)

                    counts = self.persist(
                        run_id=result.ingestion_run_id,
                        dataset_code=asset.dataset_code,
                        asset=raw_record,
                        reports=reports,
                        repo=repo,
                        source_id=source_id,
                    )
                    result.records_accepted += counts["accepted"]
                    result.records_quarantined += counts["quarantined"]
                    result.records_rejected += counts["rejected"]
                    result.duplicates_skipped += counts["duplicates"]
                    result.warnings_count += counts["warnings"]
                except DataEngineError as exc:
                    msg = f"{asset.filename}: {exc}"
                    result.errors.append(msg)
                    log_stage(
                        self.logger,
                        logging.ERROR,
                        "Asset ingestion failed",
                        source=self.source_code,
                        asset=asset.filename,
                        error=msg,
                    )
                    if repo is not None and db_run is not None:
                        repo.record_error(
                            db_run.id,
                            exc.__class__.__name__,
                            str(exc),
                            record_reference=asset.filename,
                        )

            if period_starts:
                result.coverage_start = min(period_starts)
            if period_ends:
                result.coverage_end = max(period_ends)

            if result.errors and result.records_accepted == 0 and result.duplicates_skipped == 0:
                result.status = "failed"
            elif result.errors:
                result.status = "partial"
            else:
                result.status = "completed"

        except AuthenticationError as exc:
            result.status = "auth_required"
            result.errors.append(str(exc))
            log_stage(
                self.logger,
                logging.WARNING,
                "Source authentication required",
                source=self.source_code,
                error=str(exc),
            )
            if repo is not None and db_run is not None:
                repo.record_error(db_run.id, "AuthenticationError", str(exc))
        except ConfigurationError as exc:
            result.status = "failed"
            result.errors.append(str(exc))
        except Exception as exc:
            result.status = "failed"
            result.errors.append(f"Unexpected error: {exc}")
            if repo is not None and db_run is not None:
                repo.record_error(db_run.id, exc.__class__.__name__, str(exc))
        finally:
            result.completed_at = datetime.now(timezone.utc)
            result.duration_seconds = round(time.perf_counter() - t0, 3)
            if repo is not None and db_run is not None:
                repo.finalize_ingestion_run(db_run, result)
                self.db.commit()  # type: ignore[union-attr]

        return self.report_status(result, checks=all_checks)
