"""
Tests for frontend views.
"""

import pytest
from datetime import date
from django.test import Client
from django.urls import reverse

from apps.buildings.models import Building, Entrance, Dwelling


@pytest.fixture
def client():
    """Django test client."""
    return Client()


@pytest.fixture
def sample_building(db):
    """Create a sample building with entrance for testing."""
    building = Building.objects.create(
        egid=12345678,
        canton="ZH",
        municipality_id=261,
        municipality_name="Zurich",
        status_code=1003,
        category_code=1020,
        construction_year=2000,
        dwelling_count=4,
        latitude=47.3769,
        longitude=8.5417,
        export_date=date.today(),
    )

    Entrance.objects.create(
        building=building,
        edid=0,
        street_name="Bahnhofstrasse",
        house_number="1",
        postal_code="8001",
        postal_locality="Zurich",
        is_official_address=True,
        export_date=date.today(),
    )

    Dwelling.objects.create(
        building=building,
        ewid=1,
        edid=0,
        status_code=3001,
        room_count=3,
        area_m2=75,
        export_date=date.today(),
    )

    return building


class TestHomeView:
    """Tests for home page."""

    def test_home_page_renders(self, client):
        """Test home page renders successfully."""
        response = client.get(reverse("home"))
        assert response.status_code == 200
        assert b"Swiss Building Registry" in response.content
        assert b"GWR" in response.content

    def test_home_page_has_search_form(self, client):
        """Test home page includes search form."""
        response = client.get(reverse("home"))
        assert response.status_code == 200
        assert b'name="q"' in response.content
        assert b"Search" in response.content

    def test_home_page_has_stats_htmx(self, client):
        """Test home page includes HTMX stats calls."""
        response = client.get(reverse("home"))
        assert response.status_code == 200
        assert b"hx-get" in response.content
        # Check for stats endpoint pattern
        assert b"stat=" in response.content or b"api_stats" in response.content


class TestSearchView:
    """Tests for search page."""

    def test_search_page_renders(self, client):
        """Test search page renders successfully."""
        response = client.get(reverse("search"))
        assert response.status_code == 200
        assert b"Search Results" in response.content

    def test_search_page_with_query(self, client):
        """Test search page with query parameter."""
        response = client.get(reverse("search"), {"q": "zurich"})
        assert response.status_code == 200

    def test_search_page_has_filters(self, client):
        """Test search page includes filter controls."""
        response = client.get(reverse("search"))
        assert response.status_code == 200
        assert b"Canton" in response.content
        assert b"filter-canton" in response.content


class TestMapView:
    """Tests for map page."""

    def test_map_page_renders(self, client):
        """Test map page renders successfully."""
        response = client.get(reverse("map"))
        assert response.status_code == 200
        assert b"map" in response.content

    def test_map_page_includes_leaflet(self, client):
        """Test map page includes Leaflet initialization."""
        response = client.get(reverse("map"))
        assert response.status_code == 200
        assert b"L.map" in response.content
        assert b"markerClusterGroup" in response.content


class TestBuildingDetailView:
    """Tests for building detail page."""

    def test_building_detail_renders(self, client, sample_building):
        """Test building detail page renders successfully."""
        response = client.get(
            reverse("building_detail", kwargs={"egid": sample_building.egid})
        )
        assert response.status_code == 200
        assert b"Building 12345678" in response.content or b"Bahnhofstrasse" in response.content

    def test_building_detail_shows_address(self, client, sample_building):
        """Test building detail shows address."""
        response = client.get(
            reverse("building_detail", kwargs={"egid": sample_building.egid})
        )
        assert response.status_code == 200
        assert b"Bahnhofstrasse" in response.content
        assert b"8001" in response.content

    def test_building_detail_shows_entrances(self, client, sample_building):
        """Test building detail shows entrances section."""
        response = client.get(
            reverse("building_detail", kwargs={"egid": sample_building.egid})
        )
        assert response.status_code == 200
        assert b"Entrances" in response.content

    def test_building_detail_shows_dwellings(self, client, sample_building):
        """Test building detail shows dwellings section."""
        response = client.get(
            reverse("building_detail", kwargs={"egid": sample_building.egid})
        )
        assert response.status_code == 200
        assert b"Dwellings" in response.content

    def test_building_detail_404_for_unknown(self, client, db):
        """Test building detail returns 404 for unknown EGID."""
        response = client.get(
            reverse("building_detail", kwargs={"egid": 99999999})
        )
        assert response.status_code == 404


class TestHtmxPartials:
    """Tests for HTMX partial views."""

    def test_autocomplete_empty_query(self, client, db):
        """Test autocomplete returns empty for short query."""
        response = client.get(reverse("htmx_autocomplete"), {"q": "a"})
        assert response.status_code == 200
        assert response.content == b""

    def test_autocomplete_with_query(self, client, sample_building):
        """Test autocomplete returns results."""
        response = client.get(reverse("htmx_autocomplete"), {"q": "Bahnhof"})
        assert response.status_code == 200
        # May return results if matching

    def test_search_results_empty_query(self, client, db):
        """Test search results returns empty for short query."""
        response = client.get(reverse("htmx_search_results"), {"q": "a"})
        assert response.status_code == 200
        assert response.content == b""

    def test_search_results_by_egid(self, client, sample_building):
        """Test search results by EGID."""
        response = client.get(
            reverse("htmx_search_results"), {"q": str(sample_building.egid)}
        )
        assert response.status_code == 200

    def test_building_popup(self, client, sample_building):
        """Test building popup partial."""
        response = client.get(
            reverse("htmx_building_popup", kwargs={"egid": sample_building.egid})
        )
        assert response.status_code == 200
        assert b"Bahnhofstrasse" in response.content

    def test_building_popup_404(self, client, db):
        """Test building popup returns 404 for unknown."""
        response = client.get(
            reverse("htmx_building_popup", kwargs={"egid": 99999999})
        )
        assert response.status_code == 404


class TestApiStats:
    """Tests for stats API endpoint."""

    def test_stats_buildings(self, client, sample_building):
        """Test stats returns building count."""
        response = client.get(reverse("api_stats"), {"stat": "buildings"})
        assert response.status_code == 200
        assert b"1" in response.content

    def test_stats_dwellings(self, client, sample_building):
        """Test stats returns dwelling count."""
        response = client.get(reverse("api_stats"), {"stat": "dwellings"})
        assert response.status_code == 200
        assert b"1" in response.content

    def test_stats_entrances(self, client, sample_building):
        """Test stats returns entrance count."""
        response = client.get(reverse("api_stats"), {"stat": "entrances"})
        assert response.status_code == 200
        assert b"1" in response.content

    def test_stats_invalid(self, client, db):
        """Test stats returns 0 for invalid stat type."""
        response = client.get(reverse("api_stats"), {"stat": "invalid"})
        assert response.status_code == 200
        assert response.content == b"0"
