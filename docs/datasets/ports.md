# Dataset Technical Specification — Indian Port & Shipping Activity (`ports`)

- **Provider:** Transport Research Wing (TRW), Ministry of Ports, Shipping and Waterways, Government of India
- **Official URLs:** https://shipmin.gov.in/ and https://www.shipmin.gov.in/en/publication/trw-publication
- **Access Method:** HTML publication discovery on the TRW Publications page followed by HTTP PDF download and structured table extraction using `pdfplumber`.
- **Authentication:** None required.
- **Datasets Integrated:**
  - `major_ports_monthly_cargo`: Port-wise (Overseas, Coastal, Total) and Commodity-wise monthly cargo traffic at Major Indian Ports.
  - `non_major_ports_monthly_cargo`: Monthly cargo traffic at Non-Major Ports.
- **Observation Frequency:** Monthly (with Indian financial-year cumulative columns).
- **Geographic Resolution:** Individual Major Ports (`PORT-INMAA` Chennai, `PORT-INKAM` Kamarajar/Ennore, `PORT-INTUT` V.O. Chidambaranar/V.O.C., `PORT-INNSA` JNPA, etc.) kept strictly distinct from district-level economic aggregates, plus `IND-MAJOR-PORTS` for commodity aggregates.
- **Units:** Original `Tonnes` converted deterministically to `MMT` (Million Metric Tonnes, `1e-6` factor), preserving `original_value` and `original_unit`.
- **Known Limitations:** Monthly port reports carry `Advance` (`A`) or `Provisional` (`P`) status and may be revised in subsequent releases; `revision_status` is preserved on every observation. Non-major port PDFs with image-only charts or non-standard layouts are flagged/quarantined rather than guessed.
- **License / Reuse:** Government of India public TRW publications.
