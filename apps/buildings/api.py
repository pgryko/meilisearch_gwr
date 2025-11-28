"""
Buildings API endpoints.
"""

from typing import Optional

from django.db.models import Count
from django.shortcuts import get_object_or_404
from ninja import Query, Router
from ninja.pagination import paginate, LimitOffsetPagination

from apps.buildings.models import Building, Code, Entrance, Dwelling
from apps.buildings.schemas import (
    AddressSchema,
    BuildingDetailSchema,
    BuildingFilterSchema,
    BuildingListSchema,
    BuildingListResponseSchema,
    BuildingStatsSchema,
    CodeSchema,
    CoordinatesSchema,
    DwellingSchema,
    EntranceSchema,
    ErrorSchema,
)

router = Router()


@router.get("/health/")
def health_check(request, detailed: bool = False):
    """
    Health check endpoint.

    Returns basic health status, or detailed dependency checks if detailed=true.
    """
    response = {"status": "ok", "app": "buildings"}

    if detailed:
        checks = {}

        # Database check
        try:
            Building.objects.exists()
            checks["database"] = {"status": "ok"}
        except Exception as e:
            checks["database"] = {"status": "error", "message": str(e)}
            response["status"] = "degraded"

        # Meilisearch check
        try:
            from django.conf import settings
            import meilisearch
            client = meilisearch.Client(
                settings.MEILISEARCH_URL,
                settings.MEILISEARCH_KEY
            )
            client.health()
            checks["meilisearch"] = {"status": "ok"}
        except Exception as e:
            checks["meilisearch"] = {"status": "error", "message": str(e)}
            response["status"] = "degraded"

        # Redis check
        try:
            from django.core.cache import cache
            cache.set("health_check", "ok", 10)
            if cache.get("health_check") == "ok":
                checks["redis"] = {"status": "ok"}
            else:
                checks["redis"] = {"status": "error", "message": "Cache read failed"}
                response["status"] = "degraded"
        except Exception as e:
            checks["redis"] = {"status": "error", "message": str(e)}
            response["status"] = "degraded"

        response["checks"] = checks

    return response


# NOTE: Static routes must come BEFORE dynamic routes like /{egid}/
# to avoid matching "codes" or "stats" as an egid.


@router.get("/codes/", response=list[CodeSchema])
def list_codes(request, code_type: Optional[str] = None):
    """List all GWR codes, optionally filtered by type."""
    queryset = Code.objects.all()
    if code_type:
        queryset = queryset.filter(code_type=code_type)
    return [CodeSchema.model_validate(c) for c in queryset]


@router.get(
    "/codes/{code_type}/{code_value}/",
    response={200: CodeSchema, 404: ErrorSchema},
)
def get_code(request, code_type: str, code_value: int):
    """Get a specific code by type and value."""
    code = get_object_or_404(Code, code_type=code_type, code_value=code_value)
    return CodeSchema.model_validate(code)


@router.get("/stats/", response=BuildingStatsSchema)
def get_building_stats(request, group_by: Optional[str] = None):
    """Get building statistics."""
    total = Building.objects.count()

    response = BuildingStatsSchema(total_buildings=total)

    if group_by == "canton":
        canton_counts = (
            Building.objects.values("canton")
            .annotate(count=Count("egid"))
            .order_by("-count")
        )
        response.by_canton = {item["canton"]: item["count"] for item in canton_counts}

    elif group_by == "status":
        status_counts = (
            Building.objects.values("status_code")
            .annotate(count=Count("egid"))
            .order_by("-count")
        )
        response.by_status = {
            item["status_code"]: item["count"] for item in status_counts
        }

    elif group_by == "category":
        category_counts = (
            Building.objects.values("category_code")
            .annotate(count=Count("egid"))
            .order_by("-count")
        )
        response.by_category = {
            item["category_code"]: item["count"] for item in category_counts
        }

    return response


@router.get("/", response=BuildingListResponseSchema)
def list_buildings(
    request,
    filters: BuildingFilterSchema = Query(...),
    sort: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
):
    """List buildings with optional filters and pagination."""
    queryset = Building.objects.prefetch_related("entrances")

    # Apply filters
    queryset = filters.filter(queryset)

    # Apply sorting
    if sort:
        if sort.startswith("-"):
            queryset = queryset.order_by(sort)
        else:
            queryset = queryset.order_by(sort)
    else:
        queryset = queryset.order_by("egid")

    # Get total count
    total_count = queryset.count()

    # Apply pagination
    buildings = queryset[offset : offset + limit]

    # Build response items
    items = []
    for building in buildings:
        # Get primary entrance for address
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

        items.append(
            BuildingListSchema(
                egid=building.egid,
                canton=building.canton,
                municipality_id=building.municipality_id,
                municipality_name=building.municipality_name,
                status_code=building.status_code,
                category_code=building.category_code,
                construction_year=building.construction_year,
                dwelling_count=building.dwelling_count,
                full_address=full_address,
            )
        )

    return BuildingListResponseSchema(
        items=items,
        count=total_count,
        offset=offset,
        limit=limit,
    )


# Dynamic routes with {egid} come AFTER static routes


@router.get(
    "/{egid}/",
    response={200: BuildingDetailSchema, 404: ErrorSchema},
)
def get_building(
    request,
    egid: int,
    include_entrances: bool = False,
    include_dwellings: bool = False,
):
    """Get a building by its EGID."""
    building = get_object_or_404(
        Building.objects.prefetch_related("entrances", "dwellings"),
        egid=egid,
    )

    # Get primary entrance (edid=0 or first)
    entrances = list(building.entrances.all())
    primary_entrance = None
    if entrances:
        primary_entrance = next(
            (e for e in entrances if e.edid == 0), entrances[0]
        )

    # Build address from primary entrance
    address = None
    if primary_entrance:
        address = AddressSchema(
            street_name=primary_entrance.street_name,
            house_number=primary_entrance.house_number,
            postal_code=primary_entrance.postal_code,
            postal_locality=primary_entrance.postal_locality,
        )

    # Build coordinates
    coordinates = None
    if building.latitude is not None and building.longitude is not None:
        coordinates = CoordinatesSchema(
            latitude=building.latitude,
            longitude=building.longitude,
        )

    response = BuildingDetailSchema(
        egid=building.egid,
        canton=building.canton,
        municipality_id=building.municipality_id,
        municipality_name=building.municipality_name,
        egrid=building.egrid,
        status_code=building.status_code,
        category_code=building.category_code,
        class_code=building.class_code,
        construction_year=building.construction_year,
        construction_month=building.construction_month,
        construction_period_code=building.construction_period_code,
        demolition_year=building.demolition_year,
        area_m2=building.area_m2,
        volume_m3=building.volume_m3,
        floors=building.floors,
        dwelling_count=building.dwelling_count,
        heating_system_1_code=building.heating_system_1_code,
        energy_source_1_code=building.energy_source_1_code,
        heating_system_2_code=building.heating_system_2_code,
        energy_source_2_code=building.energy_source_2_code,
        hot_water_system_1_code=building.hot_water_system_1_code,
        hot_water_energy_1_code=building.hot_water_energy_1_code,
        export_date=building.export_date,
        address=address,
        coordinates=coordinates,
    )

    if include_entrances:
        response.entrances = [
            EntranceSchema.model_validate(e) for e in entrances
        ]

    if include_dwellings:
        response.dwellings = [
            DwellingSchema.model_validate(d)
            for d in building.dwellings.all()
        ]

    return response


@router.get("/{egid}/entrances/", response={200: list[EntranceSchema], 404: ErrorSchema})
def list_building_entrances(request, egid: int):
    """List all entrances for a building."""
    building = get_object_or_404(Building, egid=egid)
    entrances = building.entrances.all()
    return [EntranceSchema.model_validate(e) for e in entrances]


@router.get("/{egid}/dwellings/", response={200: list[DwellingSchema], 404: ErrorSchema})
def list_building_dwellings(request, egid: int):
    """List all dwellings for a building."""
    building = get_object_or_404(Building, egid=egid)
    dwellings = building.dwellings.all()
    return [DwellingSchema.model_validate(d) for d in dwellings]
