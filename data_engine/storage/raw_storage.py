from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from data_engine.core.contracts import RawAssetRecord
from data_engine.core.exceptions import DataEngineError
from data_engine.storage.checksum import sha256_bytes, sha256_file


def sanitize_filename(name: str) -> str:
    """Sanitize a remote or user-supplied filename to prevent path traversal."""
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "raw_asset.bin"


class RawStorageBackend(Protocol):
    """Storage abstraction enabling future S3-compatible object storage backends."""

    def save_raw(
        self,
        *,
        source_code: str,
        dataset_code: str,
        filename: str,
        content: bytes,
        source_url: str | None = None,
        mime_type: str | None = None,
        publication_date: date | None = None,
        reference_period_start: date | None = None,
        reference_period_end: date | None = None,
        vintage: str = "initial",
        metadata: dict[str, Any] | None = None,
    ) -> RawAssetRecord: ...


class LocalRawStorage:
    """Immutable local filesystem raw asset & manifest store."""

    def __init__(self, storage_root: Path) -> None:
        self.storage_root = storage_root.resolve()
        self.raw_root = self.storage_root / "raw"
        self.manifests_root = self.storage_root / "manifests"
        self.raw_root.mkdir(parents=True, exist_ok=True)
        self.manifests_root.mkdir(parents=True, exist_ok=True)

    def _safe_target_dir(
        self,
        source_code: str,
        dataset_code: str,
        ref_date: date | None,
    ) -> Path:
        year = f"{ref_date.year:04d}" if ref_date else datetime.now(timezone.utc).strftime("%Y")
        month = f"{ref_date.month:02d}" if ref_date else datetime.now(timezone.utc).strftime("%m")
        safe_source = sanitize_filename(source_code)
        safe_dataset = sanitize_filename(dataset_code)
        target_dir = (self.raw_root / safe_source / safe_dataset / year / month).resolve()
        if not str(target_dir).startswith(str(self.raw_root)):
            raise DataEngineError(f"Unsafe raw storage path rejected: {target_dir}")
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir

    def _find_existing_by_checksum(self, directory: Path, checksum: str) -> Path | None:
        for candidate in directory.iterdir():
            if candidate.is_file() and sha256_file(candidate) == checksum:
                return candidate
        return None

    def save_raw(
        self,
        *,
        source_code: str,
        dataset_code: str,
        filename: str,
        content: bytes,
        source_url: str | None = None,
        mime_type: str | None = None,
        publication_date: date | None = None,
        reference_period_start: date | None = None,
        reference_period_end: date | None = None,
        vintage: str = "initial",
        metadata: dict[str, Any] | None = None,
    ) -> RawAssetRecord:
        checksum = sha256_bytes(content)
        ref_date = reference_period_start or publication_date
        target_dir = self._safe_target_dir(source_code, dataset_code, ref_date)

        existing = self._find_existing_by_checksum(target_dir, checksum)
        if existing is not None:
            rel_path = existing.relative_to(self.storage_root).as_posix()
            record = RawAssetRecord(
                source_code=source_code,
                dataset_code=dataset_code,
                source_url=source_url,
                original_filename=filename,
                storage_path=rel_path,
                mime_type=mime_type,
                file_size=existing.stat().st_size,
                checksum_sha256=checksum,
                publication_date=publication_date,
                reference_period_start=reference_period_start,
                reference_period_end=reference_period_end,
                vintage=vintage,
                already_existed=True,
                metadata=metadata or {},
            )
            return record

        safe_name = sanitize_filename(filename)
        dest = target_dir / safe_name
        if dest.exists():
            stem = dest.stem
            suffix = dest.suffix
            dest = target_dir / f"{stem}_{checksum[:10]}{suffix}"

        dest.write_bytes(content)
        rel_path = dest.relative_to(self.storage_root).as_posix()

        record = RawAssetRecord(
            source_code=source_code,
            dataset_code=dataset_code,
            source_url=source_url,
            original_filename=filename,
            storage_path=rel_path,
            mime_type=mime_type,
            file_size=len(content),
            checksum_sha256=checksum,
            publication_date=publication_date,
            reference_period_start=reference_period_start,
            reference_period_end=reference_period_end,
            vintage=vintage,
            already_existed=False,
            metadata=metadata or {},
        )
        self._write_manifest(record)
        return record

    def _write_manifest(self, record: RawAssetRecord) -> None:
        manifest_dir = self.manifests_root / sanitize_filename(record.source_code)
        manifest_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = manifest_dir / f"{record.dataset_code}_{record.checksum_sha256[:16]}.json"
        manifest_path.write_text(
            json.dumps(record.model_dump(mode="json"), indent=2),
            encoding="utf-8",
        )
