# Dataset Technical Specification — MoSPI Official Statistics (`mospi`)

- **Provider:** Ministry of Statistics and Programme Implementation (MoSPI), Government of India
- **Official URLs:** https://www.mospi.gov.in/, https://esankhyiki.mospi.gov.in/, https://api.mospi.gov.in/
- **Access Method:** Official MoSPI eSankhyiki paginated JSON REST API (`/api/nas/getNASData`, `/api/iip/getIIPMonthly`) via custom `MospiApiClient` (using `OP_LEGACY_SERVER_CONNECT` TLS compatibility and connecting directly to `https://api.mospi.gov.in` rather than the UAT host in `mospi-esankhyiki` v0.2.2).
- **Authentication:** Public open API (subject to rate limiting and India-egress routing).
- **Datasets Integrated:**
  - `nas_gdp_gva`: National Accounts Statistics — Quarterly & Annual Gross Domestic Product and Gross Value Added across industries (`2011-12` and `2022-23` base years, both `current_price` and `constant_price`).
  - `iip_monthly`: Monthly Index of Industrial Production (`General`, `Sectoral` — Mining, Manufacturing, Electricity, and NIC 2-digit divisions).
- **Units:** `₹ Crore` normalized to `INR_Crore`; IIP stored as `Index`.
- **Statistical Safeguards:** Base years (`2011-12` vs `2022-23`), price basis (`current` vs `constant`), series (`Current` vs `Back`), and `revision` tags are preserved in `vintage`, `dimension_key`, and `metadata` so incompatible series are never spliced. Quarterly/annual GDP is never interpolated into monthly values.
- **License / Reuse:** Government of India Open Data / NDSAP.
