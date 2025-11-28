"""
Django Ninja schemas for the Search API.
"""

from ninja import Schema


class SearchHitSchema(Schema):
    """Individual search result hit."""

    egid: int
    canton: str | None = None
    municipality_id: int | None = None
    municipality_name: str | None = None
    street_name: str | None = None
    house_number: str | None = None
    postal_code: str | None = None
    postal_locality: str | None = None
    full_address: str | None = None
    status_code: int | None = None
    category_code: int | None = None
    construction_year: int | None = None
    area_m2: int | None = None
    floors: int | None = None
    dwelling_count: int | None = None
    heating_system_1_code: int | None = None
    energy_source_1_code: int | None = None
    latitude: float | None = None
    longitude: float | None = None


class SearchResponseSchema(Schema):
    """Search response with hits and metadata."""

    hits: list[SearchHitSchema]
    estimated_total_hits: int
    processing_time_ms: int
    offset: int = 0
    limit: int = 20
    facets: dict[str, dict[str, int]] | None = None


class AutocompleteItemSchema(Schema):
    """Autocomplete suggestion item."""

    egid: int
    street_name: str | None = None
    house_number: str | None = None
    postal_code: str | None = None
    postal_locality: str | None = None
    full_address: str | None = None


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
    q: str | None = None
    canton: str | None = None
    status_code: int | None = None
    page: int = 1
    per_page: int = 20


class GeoBboxQuerySchema(Schema):
    """Query parameters for geo bounding box search."""

    top_left_lat: float
    top_left_lng: float
    bottom_right_lat: float
    bottom_right_lng: float
    q: str | None = None
    canton: str | None = None
    status_code: int | None = None
    page: int = 1
    per_page: int = 20


class HealthResponseSchema(Schema):
    """Health check response."""

    status: str
    app: str
