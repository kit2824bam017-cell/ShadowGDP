# Data Quality Rules & Quarantine Policy

`data_engine/validation/validation_engine.py` classifies every observation before persistence:

- **`ACCEPTED`**: All structural, statistical, and source-specific checks passed.
- **`ACCEPTED_WITH_WARNINGS`**: Observation is valid for storage, with advisory metadata recorded in `data_quality_checks` (e.g., ShipMin `advance`/`provisional` release status, or VIIRS pixel coverage between `10%` and `50%`).
- **`QUARANTINED`**: Observation is withheld from `observations` and written to `storage/quarantine/{source}/` for review (e.g., unresolved geographic label `UNRESOLVED`, or VIIRS pixel coverage `< 10%`).
- **`REJECTED`**: Observation fails hard structural or physical invariants (e.g., `period_start > period_end`, missing/unknown unit, `NaN`/`Inf`, or negative physical quantities such as electricity generation or cargo tonnage).
