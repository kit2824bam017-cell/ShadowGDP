# Dataset Technical Specification — Central Electricity Authority (`cea`)

- **Provider:** Central Electricity Authority (CEA), Ministry of Power, Government of India
- **Official URLs:** https://cea.nic.in/ and https://npp.gov.in/publishedReports
- **Access Method:** Automated HTML link discovery on National Power Portal (`publishedReports`) + HTTP download of BIFF8 `.xls` Excel workbooks (`xlrd` parser). No open public REST API exists.
- **Authentication:** None required (public reports).
- **Datasets Integrated:**
  - `daily_generation_dgr2`: Region-wise, State-wise, Sector-wise, Type-wise Daily Generation Reports (`dgr2-YYYY-MM-DD.xls`).
  - `daily_generation_dgr1`: All-India / Power-Region generation overview (`dgr1-YYYY-MM-DD.xls`).
  - `monthly_generation_18col`: Monthly energy generation & PLF summary (`18_col_act-1_YYYY-MMM.xls`).
- **Observation Frequency:** Daily (`dgr1`, `dgr2`) and Monthly (`18_col_act-1`).
- **Geographic Resolution:** National (`IND`), Power Grid Regions (`IND-REG-NORTH`, `IND-REG-SOUTH`, etc.), and States/UTs (`IND-TN` Tamil Nadu, etc.). Regional totals are never misattributed to individual states.
- **Units:** Original `MU` (Million Units) and `GWh` normalized to canonical `GWh` (`1 MU = 1 GWh`); capacity `MW` preserved as `MW`.
- **Known Limitations:** CEA DGR reports cover conventional monitored thermal, hydro, and nuclear stations; decentralized renewable generation is tracked separately. Spelling variations (e.g., `CHHATISGARH`) are mapped in the controlled geography registry; unmapped labels are quarantined.
- **License / Reuse:** Government of India public statistical reports.
