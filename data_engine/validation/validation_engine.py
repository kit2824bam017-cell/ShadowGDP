from __future__ import annotations

from data_engine.core.contracts import (
    NormalizedObservation,
    QualityCheckRecord,
    ValidationOutcome,
)
from data_engine.validation.quality_checks import (
    run_source_specific_checks,
    run_statistical_checks,
    run_structural_checks,
)
from data_engine.validation.schemas import RecordValidationReport


class ValidationEngine:
    """Evaluates structural, statistical, and source-specific quality rules."""

    def validate_observation(
        self, obs: NormalizedObservation
    ) -> RecordValidationReport:
        checks: list[QualityCheckRecord] = []
        checks.extend(run_structural_checks(obs))
        checks.extend(run_statistical_checks(obs))
        checks.extend(run_source_specific_checks(obs))

        statuses = {c.status for c in checks}
        if "FAILED" in statuses:
            outcome = ValidationOutcome.REJECTED
        elif "QUARANTINED" in statuses:
            outcome = ValidationOutcome.QUARANTINED
        elif "WARNING" in statuses:
            outcome = ValidationOutcome.ACCEPTED_WITH_WARNINGS
        else:
            outcome = ValidationOutcome.ACCEPTED

        validated_obs = obs.model_copy(update={"quality_status": outcome})
        messages = [
            f"{c.check_name}: {c.actual_result}"
            for c in checks
            if c.status != "PASSED"
        ]
        return RecordValidationReport(
            observation=validated_obs,
            outcome=outcome,
            checks=checks,
            messages=messages,
        )

    def validate_batch(
        self, observations: list[NormalizedObservation]
    ) -> list[RecordValidationReport]:
        return [self.validate_observation(obs) for obs in observations]
