from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class FeatureDefinitionSpec:
    """Canonical registry specification for a versioned engineered feature."""

    feature_code: str
    name: str
    description: str
    source_dataset: str
    source_indicator: str
    unit: str
    spatial_resolution: str  # district, state, power_region, major_port, country
    temporal_resolution: str  # daily, monthly, quarterly, annual
    aggregation_method: str
    transformation: str
    version: str = "1.0.0"
    is_active: bool = True
    configuration: dict[str, Any] = field(default_factory=dict)


FEATURE_REGISTRY: dict[str, FeatureDefinitionSpec] = {
    "VIIRS_RADIANCE_MEAN": FeatureDefinitionSpec(
        feature_code="VIIRS_RADIANCE_MEAN",
        name="VIIRS Nighttime Radiance (Mean)",
        description="Mean quality-filtered VNP46A2 DNB BRDF-corrected nighttime radiance proxy.",
        source_dataset="vnp46a2_ntl",
        source_indicator="DNB_BRDF_Corrected_NTL",
        unit="nW/cm2/sr",
        spatial_resolution="district",
        temporal_resolution="monthly",
        aggregation_method="pixel_centre_mean_over_valid_days",
        transformation="identity",
        configuration={"min_valid_pixel_pct": 10.0, "preferred_valid_pixel_pct": 50.0},
    ),
    "VIIRS_RADIANCE_MEDIAN": FeatureDefinitionSpec(
        feature_code="VIIRS_RADIANCE_MEDIAN",
        name="VIIRS Nighttime Radiance (Median)",
        description="Median quality-filtered VNP46A2 DNB BRDF-corrected nighttime radiance proxy.",
        source_dataset="vnp46a2_ntl",
        source_indicator="DNB_BRDF_Corrected_NTL",
        unit="nW/cm2/sr",
        spatial_resolution="district",
        temporal_resolution="monthly",
        aggregation_method="pixel_centre_median_over_valid_days",
        transformation="identity",
    ),
    "VIIRS_RADIANCE_P90": FeatureDefinitionSpec(
        feature_code="VIIRS_RADIANCE_P90",
        name="VIIRS Nighttime Radiance (90th Percentile)",
        description="90th percentile quality-filtered VNP46A2 nighttime radiance capturing urban/industrial cores.",
        source_dataset="vnp46a2_ntl",
        source_indicator="DNB_BRDF_Corrected_NTL",
        unit="nW/cm2/sr",
        spatial_resolution="district",
        temporal_resolution="monthly",
        aggregation_method="pixel_centre_p90_over_valid_days",
        transformation="identity",
    ),
    "VIIRS_VALID_PIXEL_PERCENTAGE": FeatureDefinitionSpec(
        feature_code="VIIRS_VALID_PIXEL_PERCENTAGE",
        name="VIIRS Valid Pixel Coverage (%)",
        description="Share of district pixels passing Mandatory_Quality_Flag and cloud/snow masks.",
        source_dataset="vnp46a2_ntl",
        source_indicator="Mandatory_Quality_Flag",
        unit="Percent",
        spatial_resolution="district",
        temporal_resolution="monthly",
        aggregation_method="mean_daily_coverage_pct",
        transformation="identity",
    ),
    "VIIRS_RADIANCE_LOG": FeatureDefinitionSpec(
        feature_code="VIIRS_RADIANCE_LOG",
        name="Log-Transformed Nighttime Radiance",
        description="Natural log(1 + radiance) stabilization of right-skewed regional nighttime radiance.",
        source_dataset="vnp46a2_ntl",
        source_indicator="DNB_BRDF_Corrected_NTL",
        unit="log_nW/cm2/sr",
        spatial_resolution="district",
        temporal_resolution="monthly",
        aggregation_method="pixel_centre_mean_over_valid_days",
        transformation="log1p",
    ),
    "VIIRS_RADIANCE_MOM_CHANGE": FeatureDefinitionSpec(
        feature_code="VIIRS_RADIANCE_MOM_CHANGE",
        name="Nighttime Radiance MoM Change (%)",
        description="Month-over-month percentage change in mean nighttime radiance.",
        source_dataset="vnp46a2_ntl",
        source_indicator="DNB_BRDF_Corrected_NTL",
        unit="Percent",
        spatial_resolution="district",
        temporal_resolution="monthly",
        aggregation_method="pixel_centre_mean_over_valid_days",
        transformation="pct_change_mom",
    ),
    "CEA_ENERGY_GENERATION": FeatureDefinitionSpec(
        feature_code="CEA_ENERGY_GENERATION",
        name="CEA Daily Electricity Generation",
        description="Reported daily conventional electricity generation at state, power-region, or national level.",
        source_dataset="daily_generation_dgr2",
        source_indicator="electricity_generation_daily",
        unit="GWh",
        spatial_resolution="state",
        temporal_resolution="daily",
        aggregation_method="exact_period_match",
        transformation="identity",
    ),
    "CEA_ENERGY_GENERATION_MONTHLY": FeatureDefinitionSpec(
        feature_code="CEA_ENERGY_GENERATION_MONTHLY",
        name="CEA Monthly Electricity Generation (Aggregated)",
        description="Monthly sum of daily CEA generation reports with explicit day-coverage percentage.",
        source_dataset="daily_generation_dgr2",
        source_indicator="electricity_generation_daily",
        unit="GWh",
        spatial_resolution="state",
        temporal_resolution="monthly",
        aggregation_method="daily_sum_to_monthly",
        transformation="sum",
    ),
    "CEA_MONITORED_CAPACITY": FeatureDefinitionSpec(
        feature_code="CEA_MONITORED_CAPACITY",
        name="CEA Monitored Generation Capacity",
        description="Mean monitored generation capacity at state or power-region level.",
        source_dataset="daily_generation_dgr2",
        source_indicator="electricity_monitored_capacity",
        unit="MW",
        spatial_resolution="state",
        temporal_resolution="monthly",
        aggregation_method="daily_mean_to_monthly",
        transformation="mean",
    ),
    "PORT_MONTHLY_CARGO": FeatureDefinitionSpec(
        feature_code="PORT_MONTHLY_CARGO",
        name="Major Port Monthly Cargo Handled",
        description="Total monthly overseas + coastal cargo handled at physical Major Port locations.",
        source_dataset="major_ports_monthly_cargo",
        source_indicator="port_cargo_handled",
        unit="MMT",
        spatial_resolution="major_port",
        temporal_resolution="monthly",
        aggregation_method="exact_period_match",
        transformation="identity",
    ),
    "PORT_CARGO_MOM_CHANGE": FeatureDefinitionSpec(
        feature_code="PORT_CARGO_MOM_CHANGE",
        name="Port Cargo MoM Change (%)",
        description="Month-over-month percentage change in port cargo tonnage.",
        source_dataset="major_ports_monthly_cargo",
        source_indicator="port_cargo_handled",
        unit="Percent",
        spatial_resolution="major_port",
        temporal_resolution="monthly",
        aggregation_method="exact_period_match",
        transformation="pct_change_mom",
    ),
    "MOSPI_IIP_GENERAL_INDEX": FeatureDefinitionSpec(
        feature_code="MOSPI_IIP_GENERAL_INDEX",
        name="MoSPI Index of Industrial Production (General)",
        description="Official monthly All-India IIP General Index (Base 2011-12).",
        source_dataset="iip_monthly",
        source_indicator="iip_index",
        unit="Index",
        spatial_resolution="country",
        temporal_resolution="monthly",
        aggregation_method="exact_period_match",
        transformation="identity",
        configuration={"base_year": "2011-12"},
    ),
    "MOSPI_GVA_QUARTERLY_CONSTANT": FeatureDefinitionSpec(
        feature_code="MOSPI_GVA_QUARTERLY_CONSTANT",
        name="MoSPI Quarterly Gross Value Added (Constant Prices)",
        description="Official quarterly All-India total GVA across industries at constant prices (without monthly interpolation).",
        source_dataset="nas_gdp_gva",
        source_indicator="mospi_nas_gva_constant",
        unit="INR_Crore",
        spatial_resolution="country",
        temporal_resolution="quarterly",
        aggregation_method="sum_industries_exact_quarter",
        transformation="identity",
        configuration={"base_year": "2022-23", "price_basis": "constant"},
    ),
    "MOSPI_GDP_QUARTERLY_CONSTANT": FeatureDefinitionSpec(
        feature_code="MOSPI_GDP_QUARTERLY_CONSTANT",
        name="MoSPI Quarterly Gross Domestic Product (Constant Prices)",
        description="Official quarterly All-India GDP at constant prices (preserved at quarterly frequency).",
        source_dataset="nas_gdp_gva",
        source_indicator="mospi_nas_gdp_constant",
        unit="INR_Crore",
        spatial_resolution="country",
        temporal_resolution="quarterly",
        aggregation_method="exact_period_match",
        transformation="identity",
        configuration={"base_year": "2022-23", "price_basis": "constant"},
    ),
}
