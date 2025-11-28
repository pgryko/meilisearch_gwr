"""
Django Ninja schemas for the Geodata API.
"""

from typing import Literal

from ninja import Schema


class CoordinateTransformRequestSchema(Schema):
    """Request schema for coordinate transformation."""

    # WGS84 input
    latitude: float | None = None
    longitude: float | None = None

    # LV95 input
    east: float | None = None
    north: float | None = None

    source_crs: Literal["wgs84", "lv95"]
    target_crs: Literal["wgs84", "lv95"]


class WGS84CoordinateSchema(Schema):
    """WGS84 coordinate response."""

    latitude: float
    longitude: float


class LV95CoordinateSchema(Schema):
    """LV95 coordinate response."""

    east: float
    north: float


class BuildingGeoSchema(Schema):
    """Building schema for geo queries (includes distance)."""

    egid: int
    canton: str
    municipality_id: int
    municipality_name: str
    status_code: int
    category_code: int
    construction_year: int | None = None
    latitude: float | None = None
    longitude: float | None = None
    full_address: str | None = None
    distance_meters: float | None = None


class BuildingsGeoResponseSchema(Schema):
    """Response for geo building queries."""

    items: list[BuildingGeoSchema]
    count: int


class NearestBuildingSchema(BuildingGeoSchema):
    """Nearest building response (single)."""

    pass


class NearestBuildingsResponseSchema(Schema):
    """Response for multiple nearest buildings."""

    items: list[BuildingGeoSchema]


class MunicipalityInfoSchema(Schema):
    """Municipality information schema."""

    municipality_id: int
    municipality_name: str
    canton: str
    building_count: int
    centroid_lat: float | None = None
    centroid_lng: float | None = None


class CantonBuildingsQuerySchema(Schema):
    """Query parameters for canton buildings."""

    min_lat: float | None = None
    min_lng: float | None = None
    max_lat: float | None = None
    max_lng: float | None = None
    limit: int = 20
    offset: int = 0


class HealthResponseSchema(Schema):
    """Health check response."""

    status: str
    app: str
