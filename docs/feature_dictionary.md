# SHADOWGDP Feature Dictionary (`v1.0.0`)

All features listed below are registered in [`data_engine/features/feature_registry.py`](../data_engine/features/feature_registry.py).

## 1. NASA VIIRS Nighttime Lights (`nasa_viirs`)

| Feature Code | Spatial Resolution | Temporal Resolution | Transformation / Aggregation | Unit | Current Status |
|---|---|---|---|---|---|
| `VIIRS_NTL_MEAN` | `district` | `monthly` / `daily` | High-quality BRDF NTL mean (`QF <= 1`, clear sky, pixel-centre mask) | `nW/cm2/sr` | `IMPLEMENTED_NOT_VERIFIED` (GEE auth required) |
| `VIIRS_NTL_MEDIAN` | `district` | `monthly` / `daily` | High-quality median district radiance | `nW/cm2/sr` | `IMPLEMENTED_NOT_VERIFIED` |
| `VIIRS_NTL_P90` | `district` | `monthly` | 90th-percentile core brightness | `nW/cm2/sr` | `IMPLEMENTED_NOT_VERIFIED` |
| `VIIRS_NTL_LOG_MEAN` | `district` | `monthly` | `log1p(VIIRS_NTL_MEAN)` | `log_radiance` | `IMPLEMENTED_NOT_VERIFIED` |
| `VIIRS_NTL_MOM_CHANGE` | `district` | `monthly` | Month-over-month % radiance change | `percent` | `IMPLEMENTED_NOT_VERIFIED` |
| `VIIRS_NTL_ROLLING_3M` | `district` | `monthly` | 3-month rolling mean radiance | `nW/cm2/sr` | `IMPLEMENTED_NOT_VERIFIED` |

## 2. Central Electricity Authority (`cea`)

| Feature Code | Spatial Resolution | Temporal Resolution | Transformation / Aggregation | Unit | Current Status |
|---|---|---|---|---|---|
| `CEA_ENERGY_GENERATION` | `state` / `power_station` | `daily` | Daily reported station generation | `MU` (Million Units) | `VERIFIED_WITH_REAL_DATA` |
| `CEA_ENERGY_GENERATION_MONTHLY` | `state` / `power_station` | `monthly` | Validated daily-to-monthly sum (with coverage %) | `MU` | `VERIFIED_WITH_REAL_DATA` |
| `CEA_MONITORED_CAPACITY` | `state` / `power_station` | `daily` | Reported monitored installed capacity | `MW` | `VERIFIED_WITH_REAL_DATA` |

## 3. Ministry of Ports, Shipping and Waterways (`ports`)

| Feature Code | Spatial Resolution | Temporal Resolution | Transformation / Aggregation | Unit | Current Status |
|---|---|---|---|---|---|
| `PORT_MONTHLY_CARGO` | `major_port` | `monthly` | Native major-port monthly cargo throughput | `thousand_tonnes` | `VERIFIED_WITH_REAL_DATA` |
| `PORT_CARGO_MOM_CHANGE` | `major_port` | `monthly` | Month-over-month % cargo throughput change | `percent` | `VERIFIED_WITH_REAL_DATA` |

## 4. MoSPI Official Macroeconomic Benchmarks (`mospi`)

| Feature Code | Spatial Resolution | Temporal Resolution | Transformation / Aggregation | Unit | Current Status |
|---|---|---|---|---|---|
| `MOSPI_IIP_GENERAL_INDEX` | `country` | `monthly` | Official Monthly Index of Industrial Production | `index_2011_12_100` | `VERIFIED_WITH_REAL_DATA` |
| `MOSPI_GDP_QUARTERLY_CONSTANT` | `country` | `quarterly` | Quarterly Constant-Price GDP (no monthly interpolation) | `crore_inr` | `VERIFIED_WITH_REAL_DATA` |
| `MOSPI_GVA_STATE_ANNUAL` | `state` | `annual` | Annual State GVA (when state series is available) | `crore_inr` | `VERIFIED_WITH_REAL_DATA` |
