from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UnitConversionResult:
    value: float | None
    unit: str
    original_value: float | None
    original_unit: str


# Explicit deterministic conversion factors into canonical SHADOWGDP units
_UNIT_CONVERSIONS: dict[str, tuple[str, float]] = {
    # Electricity energy -> GWh (note: 1 MU = 1 Million Units = 1 GWh)
    "MU": ("GWh", 1.0),
    "GWh": ("GWh", 1.0),
    "MWh": ("GWh", 0.001),
    "kWh": ("GWh", 1e-6),
    # Capacity / Power -> MW
    "MW": ("MW", 1.0),
    "GW": ("MW", 1000.0),
    # Port cargo -> MMT (Million Metric Tonnes)
    "Tonnes": ("MMT", 1e-6),
    "Metric Tonnes": ("MMT", 1e-6),
    "Thousand Tonnes": ("MMT", 1e-3),
    "MMT": ("MMT", 1.0),
    # Monetary official accounts -> INR Crore
    "₹ Crore": ("INR_Crore", 1.0),
    "Rs. Crore": ("INR_Crore", 1.0),
    "INR Crore": ("INR_Crore", 1.0),
    # Indices & Ratios
    "Index": ("Index", 1.0),
    "%": ("Percent", 1.0),
    "Percent": ("Percent", 1.0),
    # Satellite radiance -> nW/cm^2/sr
    "nW/cm2/sr": ("nW/cm2/sr", 1.0),
    "count": ("count", 1.0),
}


def normalize_unit(value: float | None, original_unit: str) -> UnitConversionResult:
    """Convert known measurement units while preserving original value and unit."""
    unit_key = original_unit.strip()
    mapping = _UNIT_CONVERSIONS.get(unit_key)
    if mapping is None:
        # Case-insensitive fallback
        lowered = unit_key.lower()
        for k, v in _UNIT_CONVERSIONS.items():
            if k.lower() == lowered:
                mapping = v
                break

    if mapping is None:
        return UnitConversionResult(
            value=value,
            unit=unit_key or "unknown",
            original_value=value,
            original_unit=unit_key or "unknown",
        )

    target_unit, factor = mapping
    converted = (value * factor) if value is not None else None
    return UnitConversionResult(
        value=converted,
        unit=target_unit,
        original_value=value,
        original_unit=unit_key,
    )
