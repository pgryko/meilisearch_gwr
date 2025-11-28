"""
Django Ninja schemas for the Search API.
"""

from typing import Any, Optional

from ninja import Schema


class SearchHitSchema(Schema):
    """Individual search result hit."""

    egid: int
    canton: Optional[str] = None
    municipality_id: Optional[int] = None
    municipality_name: Optional[str] = None
    street_name: Optional[str] = None
    house_number: Optional[str] = None
    postal_code: Optional[str] = None
    postal_locality: Optional[str] = None
    full_address: Optional[str] = None
    status_code: Optional[int] = None
    category_code: Optional[int] = None
    construction_year: Optional[int] = None
    area_m2: Optional[int] = None
    floors: Optional[int] = None
    dwelling_count: Optional[int] = None
    heating_system_1_code: Optional[int] = None
    energy_source_1_code: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class SearchResponseSchema(Schema):
    """Search response with hits and metadata."""

    hits: list[SearchHitSchema]
    estimated_total_hits: int
    processing_time_ms: int
    offset: int = 0
    limit: int = 20
    facets: Optional[dict[str, dict[str, int]]] = None


class AutocompleteItemSchema(Schema):
    """Autocomplete suggestion item."""

    egid: int
    street_name: Optional[str] = None
    house_number: Optional[str] = None
    postal_code: Optional[str] = None
    postal_locality: Optional[str] = None
    full_address: Optional[str] = None


class AutocompleteResponseSchema(Schema):
    """Autocomplete response."""

    suggestions: list[AutocompleteItemSchema]


class FacetResponseSchema(Schema):
    """Facet distribution response."""

    facets: dict[str, dict[str, int]]
    estimated_total_hits: int


class GeoRadiusQuerySchema(Schema):
    """Query parameters for geo radius search."""

    lat: float
    lng: float
    radius: int  # meters
    q: Optional[str] = None
    canton: Optional[str] = None
    status_code: Optional[int] = None
    page: int = 1
    per_page: int = 20


class GeoBboxQuerySchema(Schema):
    """Query parameters for geo bounding box search."""

    top_left_lat: float
    top_left_lng: float
    bottom_right_lat: float
    bottom_right_lng: float
    q: Optional[str] = None
    canton: Optional[str] = None
    status_code: Optional[int] = None
    page: int = 1
    per_page: int = 20


class HealthResponseSchema(Schema):
    """Health check response."""

    status: str
    app: str
