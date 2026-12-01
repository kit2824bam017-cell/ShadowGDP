from __future__ import annotations

from pydantic import BaseModel, Field

from data_engine.core.contracts import (
    NormalizedObservation,
    QualityCheckRecord,
    ValidationOutcome,
)


class RecordValidationReport(BaseModel):
    """Validation verdict and audit checks for a single normalized observation."""

    observation: NormalizedObservation
    outcome: ValidationOutcome
    checks: list[QualityCheckRecord] = Field(default_factory=list)
    messages: list[str] = Field(default_factory=list)
