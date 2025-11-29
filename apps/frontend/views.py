"""
Frontend views for GWR web interface.
"""

import logging

from django.core.cache import cache
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from apps.buildings.models import Building, Dwelling, Entrance
from apps.search.filters import get_sort_param, parse_request_filters
from apps.search.services import SearchService

# Cache TTL for stats queries (5 minutes)
STATS_CACHE_TTL = 300

logger = logging.getLogger(__name__)


def home(request):
    """Home page with quick search and stats."""
    return render(request, "home.html")


def search(request):
    """Search page with autocomplete and filters."""
    query = request.GET.get("q", "")
    return render(request, "search.html", {"query": query})


def map_view(request):
    """Interactive map view."""
    return render(request, "map.html")


def building_detail(request, egid: int):
    """Building detail page."""
    building = get_object_or_404(
        Building.objects.prefetch_related("entrances", "dwellings"),
        egid=egid,
    )

    # Get primary entrance
    entrances = list(building.entrances.all())
    primary_entrance = None
    if entrances:
        primary_entrance = next((e for e in entrances if e.edid == 0), entrances[0])

    context = {
        "building": building,
        "entrances": entrances,
        "primary_entrance": primary_entrance,
        "dwellings": list(building.dwellings.all()),
    }
    return render(request, "building_detail.html", context)


# HTMX Partial Views


def htmx_search_results(request):
    """HTMX partial for search results using Meilisearch."""
    query = request.GET.get("q", "")

    if not query or len(query) < 2:
        return HttpResponse("")

    # Parse filters and sort using shared utilities
    filters = parse_request_filters(request)
    sort_list = get_sort_param(request)

    try:
        # Search via Meilisearch
        service = SearchService()
        result = service.search(
            query=query,
            filters=filters if filters else None,
            sort=sort_list,
            page=1,
            per_page=20,
        )

        # Get Building objects for template compatibility (with entrances for display)
        egids = [hit["egid"] for hit in result.get("hits", [])]
        buildings_qs = Building.objects.filter(egid__in=egids).prefetch_related(
            "entrances"
        )

        # Preserve Meilisearch relevance order
        building_map = {b.egid: b for b in buildings_qs}
        ordered_buildings = [
            building_map[egid] for egid in egids if egid in building_map
        ]

        total_hits = result.get("estimatedTotalHits", len(ordered_buildings))

    except Exception as e:
        logger.warning(f"Meilisearch search failed, falling back to DB: {e}")
        # Fallback to database search if Meilisearch is unavailable
        ordered_buildings = []
        if query.isdigit():
            ordered_buildings = list(
                Building.objects.filter(egid=int(query)).prefetch_related("entrances")[
                    :10
                ]
            )
        if not ordered_buildings:
            entrances = Entrance.objects.filter(
                street_name__icontains=query
            ).select_related("building")[:10]
            seen = set()
            for e in entrances:
                if e.building and e.building.egid not in seen:
                    seen.add(e.building.egid)
                    ordered_buildings.append(e.building)
        total_hits = len(ordered_buildings)

    return render(
        request,
        "partials/search_results.html",
        {
            "buildings": ordered_buildings,
            "query": query,
            "total_hits": total_hits,
        },
    )


def htmx_autocomplete(request):
    """HTMX partial for autocomplete suggestions using Meilisearch."""
    query = request.GET.get("q", "")

    if not query or len(query) < 2:
        return HttpResponse("")

    try:
        service = SearchService()
        hits = service.autocomplete(query, limit=8)

        suggestions = []
        for hit in hits:
            suggestions.append(
                {
                    "egid": hit["egid"],
                    "address": hit.get("full_address", f"Building {hit['egid']}"),
                    "municipality": hit.get("municipality_name", ""),
                }
            )

    except Exception as e:
        logger.warning(f"Meilisearch autocomplete failed, falling back to DB: {e}")
        # Fallback to database search
        suggestions = []
        entrances = Entrance.objects.filter(
            street_name__icontains=query
        ).select_related("building")[:8]

        for entrance in entrances:
            if entrance.building:
                parts = []
                if entrance.street_name:
                    street = entrance.street_name
                    if entrance.house_number:
                        street = f"{street} {entrance.house_number}"
                    parts.append(street)
                if entrance.postal_code or entrance.postal_locality:
                    location = " ".join(
                        filter(None, [entrance.postal_code, entrance.postal_locality])
                    )
                    parts.append(location)

                suggestions.append(
                    {
                        "egid": entrance.building.egid,
                        "address": ", ".join(parts),
                        "municipality": entrance.building.municipality_name,
                    }
                )

    return render(
        request,
        "partials/autocomplete.html",
        {
            "suggestions": suggestions,
        },
    )


def htmx_building_popup(request, egid: int):
    """HTMX partial for building popup on map."""
    building = get_object_or_404(
        Building.objects.prefetch_related("entrances"),
        egid=egid,
    )

    entrances = list(building.entrances.all())
    primary_entrance = None
    if entrances:
        primary_entrance = next((e for e in entrances if e.edid == 0), entrances[0])

    return render(
        request,
        "partials/building_popup.html",
        {
            "building": building,
            "primary_entrance": primary_entrance,
        },
    )


def api_stats(request):
    """API endpoint for stats (used by HTMX on home page).

    Results are cached for STATS_CACHE_TTL seconds to avoid expensive
    COUNT queries on large tables.
    """
    stat = request.GET.get("stat")
    if not stat:
        return HttpResponse("0")

    cache_key = f"gwr_stats_{stat}"

    # Try cache first
    cached_value = cache.get(cache_key)
    if cached_value is not None:
        return HttpResponse(cached_value)

    # Cache miss - compute the count
    if stat == "buildings":
        count = Building.objects.count()
    elif stat == "dwellings":
        count = Dwelling.objects.count()
    elif stat == "entrances":
        count = Entrance.objects.count()
    else:
        return HttpResponse("0")

    formatted = f"{count:,}"
    cache.set(cache_key, formatted, STATS_CACHE_TTL)
    return HttpResponse(formatted)
