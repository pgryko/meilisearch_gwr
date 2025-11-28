"""
Geodata API endpoints for spatial queries and coordinate transformations.
"""

from django.db.models import F, Value
from django.db.models.functions import Power, Sqrt
from ninja import Query, Router

from apps.buildings.models import Building
from apps.geodata.schemas import (
    BuildingGeoSchema,
    BuildingsGeoResponseSchema,
    CoordinateTransformRequestSchema,
    HealthResponseSchema,
    LV95CoordinateSchema,
    MunicipalityInfoSchema,
    NearestBuildingsResponseSchema,
    WGS84CoordinateSchema,
)
from apps.geodata.transforms import lv95_to_wgs84, wgs84_to_lv95

router = Router()


@router.get("/health/", response=HealthResponseSchema)
def health_check(request):
    """Health check endpoint."""
    return {"status": "ok", "app": "geodata"}


@router.post("/transform/")
def transform_coordinates(request, data: CoordinateTransformRequestSchema):
    """
    Transform coordinates between coordinate systems.

    Supported transformations:
    - LV95 (Swiss national) to WGS84 (GPS/Web)
    - WGS84 to LV95
    """
    if data.source_crs == "lv95" and data.target_crs == "wgs84":
        if data.east is None or data.north is None:
            return {"error": "LV95 requires east and north coordinates"}
        lng, lat = lv95_to_wgs84(data.east, data.north)
        return WGS84CoordinateSchema(latitude=lat, longitude=lng)

    elif data.source_crs == "wgs84" and data.target_crs == "lv95":
        if data.latitude is None or data.longitude is None:
            return {"error": "WGS84 requires latitude and longitude"}
        east, north = wgs84_to_lv95(data.longitude, data.latitude)
        return LV95CoordinateSchema(east=east, north=north)

    return {"error": "Invalid transformation: source and target CRS must be different"}


def _calculate_distance_degrees(
    lat1: float, lng1: float, lat2_field: str, lng2_field: str
):
    """
    Calculate approximate distance in degrees using Euclidean distance.

    For more accurate results at larger scales, Haversine formula should be used.
    This is a simplified approximation for nearby queries.
    """
    # Approximate conversion at Swiss latitudes: 1 degree ~= 111km
    return Sqrt(
        Power(F(lat2_field) - Value(lat1), 2) + Power(F(lng2_field) - Value(lng1), 2)
    )


def _degrees_to_meters(degrees: float, latitude: float = 47.0) -> float:
    """Convert degrees to approximate meters at given latitude."""
    # 1 degree of latitude is approximately 111km
    # 1 degree of longitude varies with latitude
    import math

    lat_rad = math.radians(latitude)
    meters_per_degree = 111000 * math.cos(lat_rad)
    return degrees * meters_per_degree


def _meters_to_degrees(meters: float, latitude: float = 47.0) -> float:
    """Convert meters to approximate degrees at given latitude."""
    import math

    lat_rad = math.radians(latitude)
    meters_per_degree = 111000 * math.cos(lat_rad)
    return meters / meters_per_degree


def _build_geo_response(
    building, distance_degrees: float | None = None, center_lat: float = 47.0
) -> BuildingGeoSchema:
    """Convert building to geo schema with optional distance."""
    # Get address from entrance
    entrances = list(building.entrances.all())
    primary = next(
        (e for e in entrances if e.edid == 0), entrances[0] if entrances else None
    )

    full_address = None
    if primary:
        parts = []
        if primary.street_name:
            street = primary.street_name
            if primary.house_number:
                street = f"{street} {primary.house_number}"
            parts.append(street)
        if primary.postal_code or primary.postal_locality:
            location = " ".join(
                filter(None, [primary.postal_code, primary.postal_locality])
            )
            parts.append(location)
        full_address = ", ".join(parts)
    else:
        full_address = building.municipality_name

    distance_meters = None
    if distance_degrees is not None:
        distance_meters = _degrees_to_meters(distance_degrees, center_lat)

    return BuildingGeoSchema(
        egid=building.egid,
        canton=building.canton,
        municipality_id=building.municipality_id,
        municipality_name=building.municipality_name,
        status_code=building.status_code,
        category_code=building.category_code,
        construction_year=building.construction_year,
        latitude=building.latitude,
        longitude=building.longitude,
        full_address=full_address,
        distance_meters=distance_meters,
    )


@router.get("/buildings/radius/", response=BuildingsGeoResponseSchema)
def get_buildings_in_radius(
    request,
    lat: float | None = None,
    lng: float | None = None,
    east: float | None = None,
    north: float | None = None,
    radius: int = Query(..., description="Search radius in meters"),
    crs: str = "wgs84",
    limit: int = 20,
    offset: int = 0,
):
    """
    Find buildings within a radius of a point.

    Supports both WGS84 (lat/lng) and LV95 (east/north) coordinates.
    """
    # Convert LV95 to WGS84 if needed
    if crs == "lv95" and east is not None and north is not None:
        lng, lat = lv95_to_wgs84(east, north)
    elif lat is None or lng is None:
        return {
            "error": "Coordinates required (lat/lng for WGS84, east/north for LV95)"
        }

    # Convert radius to degrees for filtering
    radius_degrees = _meters_to_degrees(radius, lat)

    # Query buildings within radius
    queryset = (
        Building.objects.prefetch_related("entrances")
        .filter(
            latitude__isnull=False,
            longitude__isnull=False,
            latitude__gte=lat - radius_degrees,
            latitude__lte=lat + radius_degrees,
            longitude__gte=lng - radius_degrees,
            longitude__lte=lng + radius_degrees,
        )
        .annotate(
            distance=_calculate_distance_degrees(lat, lng, "latitude", "longitude")
        )
        .filter(distance__lte=radius_degrees)
        .order_by("distance")
    )

    total = queryset.count()
    buildings = queryset[offset : offset + limit]

    items = []
    for building in buildings:
        distance_deg = getattr(building, "distance", None)
        items.append(_build_geo_response(building, distance_deg, lat))

    return BuildingsGeoResponseSchema(items=items, count=total)


@router.get("/buildings/bbox/", response=BuildingsGeoResponseSchema)
def get_buildings_in_bbox(
    request,
    min_lat: float = Query(...),
    min_lng: float = Query(...),
    max_lat: float = Query(...),
    max_lng: float = Query(...),
    limit: int = 20,
    offset: int = 0,
):
    """Find buildings within a bounding box (WGS84 coordinates)."""
    queryset = (
        Building.objects.prefetch_related("entrances")
        .filter(
            latitude__isnull=False,
            longitude__isnull=False,
            latitude__gte=min_lat,
            latitude__lte=max_lat,
            longitude__gte=min_lng,
            longitude__lte=max_lng,
        )
        .order_by("egid")
    )

    total = queryset.count()
    buildings = queryset[offset : offset + limit]

    items = [_build_geo_response(b) for b in buildings]

    return BuildingsGeoResponseSchema(items=items, count=total)


@router.get("/buildings/nearest/")
def get_nearest_buildings(
    request,
    lat: float = Query(...),
    lng: float = Query(...),
    limit: int = 1,
):
    """
    Find nearest building(s) to a point.

    Returns single building if limit=1, otherwise returns list.
    """
    # Use a reasonable search radius (50km) and expand if needed
    search_radius_degrees = _meters_to_degrees(50000, lat)

    queryset = (
        Building.objects.prefetch_related("entrances")
        .filter(
            latitude__isnull=False,
            longitude__isnull=False,
            latitude__gte=lat - search_radius_degrees,
            latitude__lte=lat + search_radius_degrees,
            longitude__gte=lng - search_radius_degrees,
            longitude__lte=lng + search_radius_degrees,
        )
        .annotate(
            distance=_calculate_distance_degrees(lat, lng, "latitude", "longitude")
        )
        .order_by("distance")[:limit]
    )

    buildings = list(queryset)

    if limit == 1:
        if buildings:
            building = buildings[0]
            distance_deg = getattr(building, "distance", None)
            return _build_geo_response(building, distance_deg, lat)
        return {"error": "No buildings found"}

    items = []
    for building in buildings:
        distance_deg = getattr(building, "distance", None)
        items.append(_build_geo_response(building, distance_deg, lat))

    return NearestBuildingsResponseSchema(items=items)


@router.get(
    "/municipalities/{municipality_id}/",
    response={200: MunicipalityInfoSchema, 404: dict},
)
def get_municipality_info(request, municipality_id: int):
    """Get information about a municipality."""
    buildings = Building.objects.filter(municipality_id=municipality_id)

    if not buildings.exists():
        return 404, {"detail": "Municipality not found"}

    first_building = buildings.first()
    assert first_building is not None  # We checked exists() above

    # Calculate centroid from buildings with coordinates
    buildings_with_coords = buildings.filter(
        latitude__isnull=False, longitude__isnull=False
    )

    centroid_lat = None
    centroid_lng = None
    if buildings_with_coords.exists():
        from django.db.models import Avg

        aggregates = buildings_with_coords.aggregate(
            avg_lat=Avg("latitude"),
            avg_lng=Avg("longitude"),
        )
        centroid_lat = aggregates["avg_lat"]
        centroid_lng = aggregates["avg_lng"]

    return MunicipalityInfoSchema(
        municipality_id=municipality_id,
        municipality_name=first_building.municipality_name,
        canton=first_building.canton,
        building_count=buildings.count(),
        centroid_lat=centroid_lat,
        centroid_lng=centroid_lng,
    )


@router.get("/cantons/{canton}/buildings/", response=BuildingsGeoResponseSchema)
def list_canton_buildings(
    request,
    canton: str,
    min_lat: float | None = None,
    min_lng: float | None = None,
    max_lat: float | None = None,
    max_lng: float | None = None,
    limit: int = 20,
    offset: int = 0,
):
    """List buildings in a canton, optionally filtered by bounding box."""
    queryset = Building.objects.prefetch_related("entrances").filter(
        canton=canton.upper()
    )

    # Apply bbox filter if provided
    if all([min_lat, min_lng, max_lat, max_lng]):
        queryset = queryset.filter(
            latitude__isnull=False,
            longitude__isnull=False,
            latitude__gte=min_lat,
            latitude__lte=max_lat,
            longitude__gte=min_lng,
            longitude__lte=max_lng,
        )

    queryset = queryset.order_by("egid")
    total = queryset.count()
    buildings = queryset[offset : offset + limit]

    items = [_build_geo_response(b) for b in buildings]

    return BuildingsGeoResponseSchema(items=items, count=total)
