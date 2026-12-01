from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class GeoHierarchyItem(BaseModel):
    id: str | None = None
    code: str
    name: str
    normalized_name: str | None = None
    level: str
    parent_code: str | None = None
    country_code: str | None = None
    state_code: str | None = None
    district_code: str | None = None
    area_sq_km: float | None = None
    centroid: list[float] | None = None
    boundary_source: str | None = None
    boundary_vintage: str | None = None
    boundary_version: str | None = None


class GeographyListResponse(BaseModel):
    items: list[GeoHierarchyItem]
    total: int
    db_connected: bool


class BoundaryCollectionResponse(BaseModel):
    type: str = "FeatureCollection"
    metadata: dict[str, Any] = Field(default_factory=dict)
    features: list[dict[str, Any]] = Field(default_factory=list)
    db_connected: bool = False


class GeographyCoverageResponse(BaseModel):
    countries: int = 0
    states: int = 0
    districts: int = 0
    tamil_nadu_districts: int = 0
    boundary_vintage: str | None = None
    boundary_source: str | None = None
    db_connected: bool = False


class GeospatialRunRead(BaseModel):
    id: str
    processing_type: str
    source_dataset: str
    boundary_version: str | None = None
    start_period: date | None = None
    end_period: date | None = None
    status: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    error_details: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class GeospatialRunsResponse(BaseModel):
    items: list[GeospatialRunRead]
    total: int
    db_connected: bool


class TriggerBoundaryImportRequest(BaseModel):
    source: str = "geoboundaries_tn_pilot"
    simplified: bool = True
    dry_run: bool = False


class TriggerViirsProcessRequest(BaseModel):
    start_date: date
    end_date: date
    region: str = "TN"
    dry_run: bool = False


class JobEnqueuedResponse(BaseModel):
    job_id: str
    processing_type: str
    status: str
    message: str


class FeatureDefinitionRead(BaseModel):
    feature_code: str
    name: str
    description: str
    source_dataset: str
    source_indicator: str | None = None
    unit: str
    spatial_resolution: str
    temporal_resolution: str
    aggregation_method: str
    transformation: str
    version: str
    is_active: bool
    configuration: dict[str, Any] = Field(default_factory=dict)


class FeatureObservationRead(BaseModel):
    id: str
    feature_code: str
    geo_code: str
    geo_name: str
    geo_type: str
    period_start: date
    period_end: date
    original_frequency: str
    aligned_period: str
    alignment_method: str
    alignment_version: str
    availability_status: str
    value: float | None = None
    unit: str
    quality_status: str
    coverage_percentage: float | None = None
    feature_version: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class FeatureObservationsListResponse(BaseModel):
    items: list[FeatureObservationRead]
    total: int
    limit: int
    offset: int
    db_connected: bool


class FeatureQualityCheckRead(BaseModel):
    check_name: str
    status: str
    severity: str
    actual_value: str | None = None
    expected_value: str | None = None
    message: str | None = None


class FeatureQualitySummaryResponse(BaseModel):
    total_observations: int = 0
    pass_count: int = 0
    warning_count: int = 0
    fail_count: int = 0
    not_evaluated_count: int = 0
    by_feature: list[dict[str, Any]] = Field(default_factory=list)
    db_connected: bool = False
