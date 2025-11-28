"""
Django Ninja schemas for the Buildings API.
"""

from datetime import date
from decimal import Decimal
from typing import Optional

from ninja import FilterSchema, Schema, Field
from pydantic import ConfigDict


class CoordinatesSchema(Schema):
    """Coordinate pair in WGS84."""

    latitude: Optional[float] = None
    longitude: Optional[float] = None


class LV95CoordinatesSchema(Schema):
    """Coordinate pair in LV95 (Swiss national system)."""

    east: Optional[Decimal] = None
    north: Optional[Decimal] = None


class AddressSchema(Schema):
    """Building address from entrance."""

    street_name: Optional[str] = None
    house_number: Optional[str] = None
    postal_code: Optional[str] = None
    postal_locality: Optional[str] = None


class EntranceSchema(Schema):
    """Entrance detail schema."""

    model_config = ConfigDict(from_attributes=True)

    edid: int
    egaid: Optional[int] = None
    street_name: Optional[str] = None
    house_number: Optional[str] = None
    postal_code: Optional[str] = None
    postal_locality: Optional[str] = None
    coord_east_lv95: Optional[Decimal] = None
    coord_north_lv95: Optional[Decimal] = None
    longitude: Optional[float] = None
    latitude: Optional[float] = None
    is_official_address: bool


class DwellingSchema(Schema):
    """Dwelling detail schema."""

    model_config = ConfigDict(from_attributes=True)

    ewid: int
    edid: Optional[int] = None
    dwelling_number: Optional[str] = None
    physical_dwelling_number: Optional[str] = None
    floor_code: Optional[int] = None
    status_code: int
    area_m2: Optional[int] = None
    room_count: Optional[int] = None
    kitchen_type_code: Optional[int] = None
    construction_year: Optional[int] = None
    is_multi_dwelling: Optional[bool] = None


class BuildingBaseSchema(Schema):
    """Base building schema with essential fields."""

    model_config = ConfigDict(from_attributes=True)

    egid: int
    canton: str
    municipality_id: int
    municipality_name: str
    status_code: int
    category_code: int
    construction_year: Optional[int] = None


class BuildingListSchema(BuildingBaseSchema):
    """Schema for building list responses."""

    full_address: Optional[str] = None
    dwelling_count: Optional[int] = None


class BuildingDetailSchema(BuildingBaseSchema):
    """Detailed building schema for single building retrieval."""

    egrid: Optional[str] = None
    class_code: Optional[int] = None
    construction_month: Optional[int] = None
    construction_period_code: Optional[int] = None
    demolition_year: Optional[int] = None
    area_m2: Optional[int] = None
    volume_m3: Optional[int] = None
    floors: Optional[int] = None
    dwelling_count: Optional[int] = None
    heating_system_1_code: Optional[int] = None
    energy_source_1_code: Optional[int] = None
    heating_system_2_code: Optional[int] = None
    energy_source_2_code: Optional[int] = None
    hot_water_system_1_code: Optional[int] = None
    hot_water_energy_1_code: Optional[int] = None
    export_date: date

    # Nested schemas
    address: Optional[AddressSchema] = None
    coordinates: Optional[CoordinatesSchema] = None

    # Optional includes
    entrances: Optional[list[EntranceSchema]] = None
    dwellings: Optional[list[DwellingSchema]] = None


class BuildingFilterSchema(FilterSchema):
    """Filter schema for building list queries."""

    canton: Optional[str] = Field(None, q="canton")
    municipality_id: Optional[int] = Field(None, q="municipality_id")
    status_code: Optional[int] = Field(None, q="status_code")
    category_code: Optional[int] = Field(None, q="category_code")
    heating_system_1_code: Optional[int] = Field(None, q="heating_system_1_code")
    energy_source_1_code: Optional[int] = Field(None, q="energy_source_1_code")
    construction_year_min: Optional[int] = Field(None, q="construction_year__gte")
    construction_year_max: Optional[int] = Field(None, q="construction_year__lte")
    area_min: Optional[int] = Field(None, q="area_m2__gte")
    area_max: Optional[int] = Field(None, q="area_m2__lte")
    floors_min: Optional[int] = Field(None, q="floors__gte")
    floors_max: Optional[int] = Field(None, q="floors__lte")
    dwelling_count_min: Optional[int] = Field(None, q="dwelling_count__gte")
    dwelling_count_max: Optional[int] = Field(None, q="dwelling_count__lte")


class PaginatedResponseSchema(Schema):
    """Base schema for paginated responses."""

    items: list
    count: int
    offset: int = 0
    limit: int = 20


class BuildingListResponseSchema(Schema):
    """Paginated building list response."""

    items: list[BuildingListSchema]
    count: int
    offset: int = 0
    limit: int = 20


class CodeSchema(Schema):
    """GWR code schema."""

    model_config = ConfigDict(from_attributes=True)

    code_type: str
    code_value: int
    description_de: Optional[str] = None
    description_short_de: Optional[str] = None
    description_fr: Optional[str] = None
    description_short_fr: Optional[str] = None
    description_it: Optional[str] = None
    description_short_it: Optional[str] = None


class BuildingStatsSchema(Schema):
    """Building statistics response."""

    total_buildings: int
    by_canton: Optional[dict[str, int]] = None
    by_status: Optional[dict[int, int]] = None
    by_category: Optional[dict[int, int]] = None


class ErrorSchema(Schema):
    """Error response schema."""

    detail: str
