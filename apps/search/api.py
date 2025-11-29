"""
Search API endpoints using Meilisearch.
"""

from ninja import Query, Router
from ninja.throttling import AnonRateThrottle

from apps.search.schemas import (
    AutocompleteItemSchema,
    AutocompleteResponseSchema,
    FacetResponseSchema,
    HealthResponseSchema,
    SearchHitSchema,
    SearchResponseSchema,
)
from apps.search.services import SearchService

router = Router(
    throttle=[AnonRateThrottle("60/m")],  # Stricter limit for search endpoints
)


def _get_search_service() -> SearchService:
    """Get or create search service instance."""
    return SearchService()


@router.get("/health/", response=HealthResponseSchema)
def health_check(request):
    """Health check endpoint."""
    return {"status": "ok", "app": "search"}


@router.get("/buildings/", response=SearchResponseSchema)
def search_buildings(
    request,
    q: str = "",
    canton: str | None = None,
    municipality_id: int | None = None,
    status_code: int | None = None,
    category_code: int | None = None,
    construction_year_min: int | None = None,
    construction_year_max: int | None = None,
    heating_system_1_code: int | None = None,
    sort: str | None = None,
    page: int = 1,
    per_page: int = 20,
):
    """
    Search buildings using Meilisearch.

    - **q**: Text search query (searches addresses, streets, etc.)
    - **canton**: Filter by canton code (e.g., ZH, BE)
    - **municipality_id**: Filter by municipality ID
    - **status_code**: Filter by building status
    - **category_code**: Filter by building category
    - **construction_year_min/max**: Filter by construction year range
    - **heating_system_1_code**: Filter by primary heating system
    - **sort**: Sort expression (e.g., "construction_year:desc")
    - **page**: Page number (1-indexed)
    - **per_page**: Results per page
    """
    service = _get_search_service()

    # Build filters dict
    filters = {}
    if canton:
        filters["canton"] = canton
    if municipality_id:
        filters["municipality_id"] = municipality_id
    if status_code:
        filters["status_code"] = status_code
    if category_code:
        filters["category_code"] = category_code
    if construction_year_min:
        filters["construction_year_min"] = construction_year_min
    if construction_year_max:
        filters["construction_year_max"] = construction_year_max
    if heating_system_1_code:
        filters["heating_system_1_code"] = heating_system_1_code

    # Parse sort expression
    sort_list = None
    if sort:
        sort_list = [sort]

    result = service.search(
        query=q,
        filters=filters if filters else None,
        sort=sort_list,
        page=page,
        per_page=per_page,
    )

    # Transform hits to schema
    hits = [SearchHitSchema(**hit) for hit in result.get("hits", [])]

    return SearchResponseSchema(
        hits=hits,
        estimated_total_hits=result.get("estimatedTotalHits", 0),
        processing_time_ms=result.get("processingTimeMs", 0),
        offset=(page - 1) * per_page,
        limit=per_page,
        facets=result.get("facetDistribution"),
    )


@router.get("/autocomplete/", response=AutocompleteResponseSchema)
def autocomplete(
    request,
    q: str = Query(..., description="Search query"),
    limit: int = 10,
):
    """
    Get autocomplete suggestions for address search.

    Returns a list of matching buildings with their addresses.
    """
    service = _get_search_service()

    suggestions = service.autocomplete(query=q, limit=limit)

    return AutocompleteResponseSchema(
        suggestions=[AutocompleteItemSchema(**s) for s in suggestions]
    )


@router.get("/buildings/radius/", response=SearchResponseSchema)
def search_geo_radius(
    request,
    lat: float = Query(..., description="Center latitude (WGS84)"),
    lng: float = Query(..., description="Center longitude (WGS84)"),
    radius: int = Query(..., description="Search radius in meters"),
    q: str = "",
    canton: str | None = None,
    status_code: int | None = None,
    sort: str | None = None,
    page: int = 1,
    per_page: int = 20,
):
    """
    Search buildings within a radius of a geographic point.

    - **lat**: Center point latitude (WGS84)
    - **lng**: Center point longitude (WGS84)
    - **radius**: Search radius in meters
    - **q**: Optional text search query
    - **canton**: Optional canton filter
    - **status_code**: Optional status filter
    - **sort**: Sort expression
    - **page**: Page number
    - **per_page**: Results per page
    """
    service = _get_search_service()

    # Build filters
    filters = {}
    if canton:
        filters["canton"] = canton
    if status_code:
        filters["status_code"] = status_code

    # Parse sort
    sort_list = [sort] if sort else None

    result = service.search_geo_radius(
        latitude=lat,
        longitude=lng,
        radius_meters=radius,
        query=q,
        filters=filters if filters else None,
        sort=sort_list,
        page=page,
        per_page=per_page,
    )

    hits = [SearchHitSchema(**hit) for hit in result.get("hits", [])]

    return SearchResponseSchema(
        hits=hits,
        estimated_total_hits=result.get("estimatedTotalHits", 0),
        processing_time_ms=result.get("processingTimeMs", 0),
        offset=(page - 1) * per_page,
        limit=per_page,
    )


@router.get("/buildings/bbox/", response=SearchResponseSchema)
def search_geo_bbox(
    request,
    top_left_lat: float = Query(..., description="Top-left corner latitude"),
    top_left_lng: float = Query(..., description="Top-left corner longitude"),
    bottom_right_lat: float = Query(..., description="Bottom-right corner latitude"),
    bottom_right_lng: float = Query(..., description="Bottom-right corner longitude"),
    q: str = "",
    canton: str | None = None,
    status_code: int | None = None,
    sort: str | None = None,
    page: int = 1,
    per_page: int = 20,
):
    """
    Search buildings within a geographic bounding box.

    - **top_left_lat/lng**: Top-left corner coordinates
    - **bottom_right_lat/lng**: Bottom-right corner coordinates
    - **q**: Optional text search query
    - **canton**: Optional canton filter
    - **status_code**: Optional status filter
    - **sort**: Sort expression
    - **page**: Page number
    - **per_page**: Results per page
    """
    service = _get_search_service()

    # Build filters
    filters = {}
    if canton:
        filters["canton"] = canton
    if status_code:
        filters["status_code"] = status_code

    # Parse sort
    sort_list = [sort] if sort else None

    result = service.search_geo_bbox(
        top_left=(top_left_lat, top_left_lng),
        bottom_right=(bottom_right_lat, bottom_right_lng),
        query=q,
        filters=filters if filters else None,
        sort=sort_list,
        page=page,
        per_page=per_page,
    )

    hits = [SearchHitSchema(**hit) for hit in result.get("hits", [])]

    return SearchResponseSchema(
        hits=hits,
        estimated_total_hits=result.get("estimatedTotalHits", 0),
        processing_time_ms=result.get("processingTimeMs", 0),
        offset=(page - 1) * per_page,
        limit=per_page,
    )


@router.get("/facets/", response=FacetResponseSchema)
def get_facets(
    request,
    facets: str = Query(..., description="Comma-separated list of facet fields"),
    q: str = "",
):
    """
    Get facet distribution for specified fields.

    - **facets**: Comma-separated field names (e.g., "canton,status_code")
    - **q**: Optional text query to limit facet scope
    """
    service = _get_search_service()

    facet_list = [f.strip() for f in facets.split(",")]

    result = service.search(
        query=q,
        facets=facet_list,
        per_page=0,  # We only want facets, not results
    )

    return FacetResponseSchema(
        facets=result.get("facetDistribution", {}),
        estimated_total_hits=result.get("estimatedTotalHits", 0),
    )
