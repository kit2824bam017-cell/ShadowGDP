from __future__ import annotations

import math
import statistics


def safe_log1p(value: float | None) -> tuple[float | None, str | None]:
    """Compute `ln(1 + x)` for non-negative inputs; returns warning on negative/null."""
    if value is None or not math.isfinite(value):
        return None, "missing_input"
    if value < 0.0:
        return None, f"negative_input_for_log1p:{value}"
    return round(math.log1p(value), 6), None


def safe_percentage_change(
    current: float | None, previous: float | None
) -> tuple[float | None, str | None]:
    """Compute `(x_t - x_{t-1}) / |x_{t-1}| * 100` with explicit zero-denominator guard."""
    if current is None or previous is None:
        return None, "missing_input_for_pct_change"
    if not (math.isfinite(current) and math.isfinite(previous)):
        return None, "non_finite_input"
    if abs(previous) < 1e-12:
        return None, "zero_denominator"
    return round(((current - previous) / abs(previous)) * 100.0, 4), None


def rolling_mean_std(values: list[float | None], window: int = 3) -> tuple[float | None, float | None]:
    """Compute rolling mean and sample/population std over recent non-null values."""
    valid = [v for v in values[-window:] if v is not None and math.isfinite(v)]
    if not valid:
        return None, None
    mean_v = round(statistics.mean(valid), 4)
    std_v = round(statistics.pstdev(valid), 4) if len(valid) > 1 else 0.0
    return mean_v, std_v
