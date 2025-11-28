"""
Django Ninja schemas for the Buildings API.
"""

from datetime import date
from decimal import Decimal

from ninja import Field, FilterSchema, Schema
from pydantic import ConfigDict


class CoordinatesSchema(Schema):
    """Coordinate pair in WGS84."""

    latitude: float | None = None
    longitude: float | None = None


class LV95CoordinatesSchema(Schema):
    """Coordinate pair in LV95 (Swiss national system)."""

    east: Decimal | None = None
    north: Decimal | None = None


class AddressSchema(Schema):
    """Building address from entrance."""

    street_name: str | None = None
    house_number: str | None = None
    postal_code: str | None = None
    postal_locality: str | None = None


class EntranceSchema(Schema):
    """Entrance detail schema."""

    model_config = ConfigDict(from_attributes=True)

    edid: int
    egaid: int | None = None
    street_name: str | None = None
    house_number: str | None = None
    postal_code: str | None = None
    postal_locality: str | None = None
    coord_east_lv95: Decimal | None = None
    coord_north_lv95: Decimal | None = None
    longitude: float | None = None
    latitude: float | None = None
    is_official_address: bool


class DwellingSchema(Schema):
    """Dwelling detail schema."""

    model_config = ConfigDict(from_attributes=True)

    ewid: int
    edid: int | None = None
    dwelling_number: str | None = None
    physical_dwelling_number: str | None = None
    floor_code: int | None = None
    status_code: int
    area_m2: int | None = None
    room_count: int | None = None
    kitchen_type_code: int | None = None
    construction_year: int | None = None
    is_multi_dwelling: bool | None = None


class BuildingBaseSchema(Schema):
    """Base building schema with essential fields."""

    model_config = ConfigDict(from_attributes=True)

    egid: int
    canton: str
    municipality_id: int
    municipality_name: str
    status_code: int
    category_code: int
    construction_year: int | None = None


class BuildingListSchema(BuildingBaseSchema):
    """Schema for building list responses."""

    full_address: str | None = None
    dwelling_count: int | None = None


class BuildingDetailSchema(BuildingBaseSchema):
    """Detailed building schema for single building retrieval."""

    egrid: str | None = None
    class_code: int | None = None
    construction_month: int | None = None
    construction_period_code: int | None = None
    demolition_year: int | None = None
    area_m2: int | None = None
    volume_m3: int | None = None
    floors: int | None = None
    dwelling_count: int | None = None
    heating_system_1_code: int | None = None
    energy_source_1_code: int | None = None
    heating_system_2_code: int | None = None
    energy_source_2_code: int | None = None
    hot_water_system_1_code: int | None = None
    hot_water_energy_1_code: int | None = None
    export_date: date

    # Nested schemas
    address: AddressSchema | None = None
    coordinates: CoordinatesSchema | None = None

    # Optional includes
    entrances: list[EntranceSchema] | None = None
    dwellings: list[DwellingSchema] | None = None


class BuildingFilterSchema(FilterSchema):
    """Filter schema for building list queries."""

    canton: str | None = Field(None, q="canton")
    municipality_id: int | None = Field(None, q="municipality_id")
    status_code: int | None = Field(None, q="status_code")
    category_code: int | None = Field(None, q="category_code")
    heating_system_1_code: int | None = Field(None, q="heating_system_1_code")
    energy_source_1_code: int | None = Field(None, q="energy_source_1_code")
    construction_year_min: int | None = Field(None, q="construction_year__gte")
    construction_year_max: int | None = Field(None, q="construction_year__lte")
    area_min: int | None = Field(None, q="area_m2__gte")
    area_max: int | None = Field(None, q="area_m2__lte")
    floors_min: int | None = Field(None, q="floors__gte")
    floors_max: int | None = Field(None, q="floors__lte")
    dwelling_count_min: int | None = Field(None, q="dwelling_count__gte")
    dwelling_count_max: int | None = Field(None, q="dwelling_count__lte")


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
    description_de: str | None = None
    description_short_de: str | None = None
    description_fr: str | None = None
    description_short_fr: str | None = None
    description_it: str | None = None
    description_short_it: str | None = None


class BuildingStatsSchema(Schema):
    """Building statistics response."""

    total_buildings: int
    by_canton: dict[str, int] | None = None
    by_status: dict[int, int] | None = None
    by_category: dict[int, int] | None = None


class ErrorSchema(Schema):
    """Error response schema."""

    detail: str
