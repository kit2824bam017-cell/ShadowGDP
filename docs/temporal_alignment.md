# Temporal Alignment & Anti-Lookahead Methodology

Implemented in [`data_engine/temporal/`](../data_engine/temporal/):
- [`temporal_alignment.py`](../data_engine/temporal/temporal_alignment.py) (`ALIGNMENT_VERSION = "1.0.0"`)
- [`frequency_conversion.py`](../data_engine/temporal/frequency_conversion.py)
- [`coverage_calculator.py`](../data_engine/temporal/coverage_calculator.py)

## Core Rules

1. **Preserve Original Frequency Integrity:**
   - Every `FeatureObservation` stores `original_frequency` (`daily`, `monthly`, `quarterly`, or `annual`), `period_start`, `period_end`, and canonical `aligned_period` (`YYYY-MM-DD`, `YYYY-MM`, `YYYY-Qn`, or `YYYY`).
   - Quarterly GDP/GVA (`MOSPI_GDP_QUARTERLY_CONSTANT`) and monthly IIP (`MOSPI_IIP_GENERAL_INDEX`) are **never** interpolated into artificial daily or monthly series.

2. **Safe Upward Aggregation Only (Daily → Monthly):**
   - Daily feeds such as CEA power generation (`cea`) and VIIRS daily NTL support deterministic upward rollup to monthly `aligned_period` (`YYYY-MM`) with `alignment_method = "daily_to_monthly_sum"` or `"daily_to_monthly_mean"`.
   - Monthly rollups compute `coverage_percentage = (observed_days / expected_days_in_month) * 100`. If coverage falls below `70%` (configurable per pipeline), quality checks flag `WARNING` or `INSUFFICIENT_DATA` rather than reporting sparse sums as complete monthly totals.

3. **Zero Look-Ahead Bias (`passes_as_of_filter`):**
   - Point-in-time feature extraction enforces `period_end <= as_of_date` and (when publication timestamp is known) `published_at.date() <= as_of_date`.
   - Future releases or revised vintages published after `as_of_date` are excluded when reconstructing historical feature snapshots.
