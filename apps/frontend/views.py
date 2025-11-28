"""
Frontend views for GWR web interface.
"""

from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from apps.buildings.models import Building, Dwelling, Entrance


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
    """HTMX partial for search results."""
    query = request.GET.get("q", "")

    if not query or len(query) < 2:
        return HttpResponse("")

    # Search by EGID if numeric
    buildings = []
    if query.isdigit():
        buildings = Building.objects.filter(egid=int(query))[:10]

    # Fall back to address search via entrances
    if not buildings:
        entrances = Entrance.objects.filter(
            street_name__icontains=query
        ).select_related("building")[:10]
        buildings = [e.building for e in entrances if e.building]

    # Deduplicate while preserving order
    seen = set()
    unique_buildings = []
    for b in buildings:
        if b.egid not in seen:
            seen.add(b.egid)
            unique_buildings.append(b)

    return render(
        request,
        "partials/search_results.html",
        {
            "buildings": unique_buildings,
            "query": query,
        },
    )


def htmx_autocomplete(request):
    """HTMX partial for autocomplete suggestions."""
    query = request.GET.get("q", "")

    if not query or len(query) < 2:
        return HttpResponse("")

    suggestions = []

    # Search entrances for address matches
    entrances = Entrance.objects.filter(street_name__icontains=query).select_related(
        "building"
    )[:8]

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
    """API endpoint for stats (used by HTMX on home page)."""
    stat = request.GET.get("stat")

    if stat == "buildings":
        count = Building.objects.count()
        return HttpResponse(f"{count:,}")
    elif stat == "dwellings":
        count = Dwelling.objects.count()
        return HttpResponse(f"{count:,}")
    elif stat == "entrances":
        count = Entrance.objects.count()
        return HttpResponse(f"{count:,}")

    return HttpResponse("0")
