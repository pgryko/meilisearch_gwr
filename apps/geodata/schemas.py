"""
Django Ninja schemas for the Geodata API.
"""

from decimal import Decimal
from typing import Literal, Optional

from ninja import Schema


class CoordinateTransformRequestSchema(Schema):
    """Request schema for coordinate transformation."""

    # WGS84 input
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    # LV95 input
    east: Optional[float] = None
    north: Optional[float] = None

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
    construction_year: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    full_address: Optional[str] = None
    distance_meters: Optional[float] = None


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
    centroid_lat: Optional[float] = None
    centroid_lng: Optional[float] = None


class CantonBuildingsQuerySchema(Schema):
    """Query parameters for canton buildings."""

    min_lat: Optional[float] = None
    min_lng: Optional[float] = None
    max_lat: Optional[float] = None
    max_lng: Optional[float] = None
    limit: int = 20
    offset: int = 0


class HealthResponseSchema(Schema):
    """Health check response."""

    status: str
    app: str
