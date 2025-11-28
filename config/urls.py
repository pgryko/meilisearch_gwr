"""
URL configuration for GWR microservice.
"""

from django.contrib import admin
from django.urls import path
from ninja import NinjaAPI

from apps.buildings.api import router as buildings_router
from apps.frontend import views as frontend_views
from apps.geodata.api import router as geodata_router
from apps.search.api import router as search_router

api = NinjaAPI(
    title="GWR API",
    version="1.0.0",
    description="Swiss Federal Building Registry (GWR) API",
)

api.add_router("/buildings/", buildings_router, tags=["buildings"])
api.add_router("/search/", search_router, tags=["search"])
api.add_router("/geo/", geodata_router, tags=["geodata"])

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", api.urls),
    # Frontend views
    path("", frontend_views.home, name="home"),
    path("search/", frontend_views.search, name="search"),
    path("map/", frontend_views.map_view, name="map"),
    path(
        "building/<int:egid>/", frontend_views.building_detail, name="building_detail"
    ),
    # HTMX partials
    path(
        "htmx/search-results/",
        frontend_views.htmx_search_results,
        name="htmx_search_results",
    ),
    path(
        "htmx/autocomplete/", frontend_views.htmx_autocomplete, name="htmx_autocomplete"
    ),
    path(
        "htmx/building-popup/<int:egid>/",
        frontend_views.htmx_building_popup,
        name="htmx_building_popup",
    ),
    # Stats API (for home page HTMX)
    path("api/stats/", frontend_views.api_stats, name="api_stats"),
]
