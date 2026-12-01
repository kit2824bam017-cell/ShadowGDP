from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceDefinition:
    """Authoritative metadata for an external SHADOWGDP data provider."""

    source_code: str
    source_name: str
    provider: str
    source_type: str
    base_url: str
    access_method: str
    expected_frequency: str
    description: str
    license_info: str
    datasets: tuple[str, ...]


SOURCE_DEFINITIONS: dict[str, SourceDefinition] = {
    "nasa_viirs": SourceDefinition(
        source_code="nasa_viirs",
        source_name="NASA VIIRS Nighttime Lights (VNP46A2)",
        provider="NASA / Google Earth Engine",
        source_type="satellite_raster",
        base_url="https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP46A2",
        access_method="google_earth_engine_api",
        expected_frequency="daily_source_monthly_aggregate",
        description=(
            "VIIRS Lunar Gap-Filled BRDF Nighttime Lights Daily L3 Global 500m "
            "(collection NASA/VIIRS/002/VNP46A2)."
        ),
        license_info="NASA Earth Science Data Policy (open with Earthdata/GEE account).",
        datasets=("vnp46a2_ntl",),
    ),
    "cea": SourceDefinition(
        source_code="cea",
        source_name="Central Electricity Authority (CEA / NPP)",
        provider="Central Electricity Authority, Ministry of Power, Govt. of India",
        source_type="excel_reports",
        base_url="https://npp.gov.in/publishedReports",
        access_method="http_excel_discovery",
        expected_frequency="daily_and_monthly",
        description=(
            "Official Daily Generation Reports (DGR1/DGR2) and Monthly Generation "
            "Reports (18_col_act) published via CEA / National Power Portal."
        ),
        license_info="Government of India public statistical reports (cea.nic.in / npp.gov.in).",
        datasets=("daily_generation_dgr2", "monthly_generation_18col"),
    ),
    "mospi": SourceDefinition(
        source_code="mospi",
        source_name="MoSPI Official Economic Statistics (eSankhyiki)",
        provider="Ministry of Statistics and Programme Implementation, Govt. of India",
        source_type="rest_api",
        base_url="https://api.mospi.gov.in",
        access_method="rest_api_json",
        expected_frequency="monthly_quarterly_annual",
        description=(
            "National Accounts Statistics (NAS: GDP, GVA) and Index of Industrial "
            "Production (IIP) via official eSankhyiki REST API."
        ),
        license_info="Government of India Open Data / National Data Sharing & Accessibility Policy (NDSAP).",
        datasets=("nas_gdp_gva", "iip_monthly"),
    ),
    "ports": SourceDefinition(
        source_code="ports",
        source_name="Ministry of Ports, Shipping & Waterways (TRW)",
        provider="Transport Research Wing, Ministry of Ports, Shipping & Waterways, Govt. of India",
        source_type="pdf_reports",
        base_url="https://www.shipmin.gov.in/en/publication/trw-publication",
        access_method="http_pdf_table_extraction",
        expected_frequency="monthly",
        description=(
            "Monthly cargo traffic handled at Major and Non-Major Indian ports "
            "(port-wise overseas/coastal volumes and commodity-wise breakdowns)."
        ),
        license_info="Government of India public TRW statistical publications (shipmin.gov.in).",
        datasets=("major_ports_monthly_cargo", "non_major_ports_monthly_cargo"),
    ),
}
