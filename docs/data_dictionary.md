# SHADOWGDP Data Dictionary (Milestone 2)

SHADOWGDP enforces a strict separation between four data layers:

1. **Raw Source Assets (`storage/raw/` + `source_snapshots`)**
   Immutable downloaded spreadsheets (`.xls`), port reports (`.pdf`), and API JSON responses (`mospi_nas_*.json`, `vnp46a2_*.json`) identified by SHA-256 checksum.
2. **Normalized Observations (`observations`)**
   Canonical records validated by `ValidationEngine` and linked via `raw_asset_id` and `ingestion_id`.
3. **Derived Observations (`observations` with `is_derived = true`)**
   Explicit temporal/spatial aggregations (e.g., monthly mean/median VIIRS radiance derived from daily quality-controlled observations), never mixed silently with direct measurements.
4. **Future Engineered Features & Model Inputs (`feature_values` / `ml_engine/` — Milestones 3–6)**
   Seasonally adjusted, standardized signals derived from accepted observations in downstream analytical modules.

## Canonical Normalized Metrics (Milestone 2)

| Metric | Source | Frequency | Canonical Unit | Notes |
| --- | --- | --- | --- | --- |
| `ntl_mean_radiance` | `nasa_viirs` | `daily` / `monthly` | `nW/cm2/sr` | `dimension_key` separates `direct_brdf` vs `gap_filled_brdf` |
| `ntl_median_radiance` | `nasa_viirs` | `monthly` | `nW/cm2/sr` | Derived monthly median (`is_derived=true`) |
| `electricity_generation_daily` | `cea` | `daily` | `GWh` | Converted 1:1 from `MU`; `dimension_key` preserves `sector` & `fuel` |
| `electricity_monitored_capacity` | `cea` | `daily` | `MW` | Monitored generation capacity |
| `electricity_generation_monthly` | `cea` | `monthly` | `GWh` | From CEA `18_col_act-1` monthly summary |
| `mospi_nas_gdp_constant` / `_current` | `mospi` | `quarterly` / `annual` | `INR_Crore` | `dimension_key` preserves `base_year`, `series`, `industry` |
| `mospi_nas_gva_constant` / `_current` | `mospi` | `quarterly` / `annual` | `INR_Crore` | Sectoral GVA; incompatible base years never spliced |
| `iip_index` | `mospi` | `monthly` | `Index` | Base year & NIC category preserved in `dimension_key` |
| `port_cargo_handled` | `ports` | `monthly` | `MMT` | Converted from `Tonnes` (`1e-6`); `traffic=Overseas\|Coastal\|Total` |
| `commodity_cargo_handled` | `ports` | `monthly` | `MMT` | All Major Ports commodity breakdown |
