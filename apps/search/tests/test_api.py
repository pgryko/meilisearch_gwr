"""
Tests for Search API endpoints.

TDD: Write tests first, then implement the API endpoints.
"""

from unittest.mock import patch

import pytest
from django.test import Client

pytestmark = pytest.mark.django_db


class TestSearchEndpoint:
    """Tests for GET /api/v1/search/buildings/"""

    @patch("apps.search.services.SearchService.search")
    def test_search_buildings_basic(self, mock_search, client):
        """Test basic text search."""
        mock_search.return_value = {
            "hits": [
                {
                    "egid": 12345678,
                    "full_address": "Bahnhofstrasse 1, 8001 Zürich",
                    "canton": "ZH",
                }
            ],
            "estimatedTotalHits": 1,
            "processingTimeMs": 5,
            "offset": 0,
            "limit": 20,
        }

        response = client.get("/api/v1/search/buildings/?q=Bahnhofstrasse")

        assert response.status_code == 200
        data = response.json()
        assert "hits" in data
        assert len(data["hits"]) == 1
        assert data["hits"][0]["egid"] == 12345678

    @patch("apps.search.services.SearchService.search")
    def test_search_buildings_with_filters(self, mock_search, client):
        """Test search with filters."""
        mock_search.return_value = {
            "hits": [{"egid": 12345678, "canton": "ZH"}],
            "estimatedTotalHits": 1,
            "processingTimeMs": 5,
            "offset": 0,
            "limit": 20,
        }

        response = client.get(
            "/api/v1/search/buildings/?q=strasse&canton=ZH&status_code=1004"
        )

        assert response.status_code == 200
        mock_search.assert_called_once()

    @patch("apps.search.services.SearchService.search")
    def test_search_buildings_pagination(self, mock_search, client):
        """Test search pagination."""
        mock_search.return_value = {
            "hits": [{"egid": i} for i in range(10)],
            "estimatedTotalHits": 100,
            "processingTimeMs": 5,
            "offset": 20,
            "limit": 10,
        }

        response = client.get("/api/v1/search/buildings/?q=test&page=3&per_page=10")

        assert response.status_code == 200
        data = response.json()
        assert "estimated_total_hits" in data
        assert data["estimated_total_hits"] == 100

    @patch("apps.search.services.SearchService.search")
    def test_search_buildings_with_sort(self, mock_search, client):
        """Test search with sorting."""
        mock_search.return_value = {
            "hits": [
                {"egid": 1, "construction_year": 2020},
                {"egid": 2, "construction_year": 2010},
            ],
            "estimatedTotalHits": 2,
            "processingTimeMs": 5,
            "offset": 0,
            "limit": 20,
        }

        response = client.get("/api/v1/search/buildings/?sort=construction_year:desc")

        assert response.status_code == 200
        data = response.json()
        assert len(data["hits"]) == 2

    @patch("apps.search.services.SearchService.search")
    def test_search_empty_query_returns_all(self, mock_search, client):
        """Test empty query returns all buildings."""
        mock_search.return_value = {
            "hits": [{"egid": i} for i in range(20)],
            "estimatedTotalHits": 1000,
            "processingTimeMs": 10,
            "offset": 0,
            "limit": 20,
        }

        response = client.get("/api/v1/search/buildings/")

        assert response.status_code == 200
        data = response.json()
        assert len(data["hits"]) == 20


class TestAutocompleteEndpoint:
    """Tests for GET /api/v1/search/autocomplete/"""

    @patch("apps.search.services.SearchService.autocomplete")
    def test_autocomplete_basic(self, mock_autocomplete, client):
        """Test basic autocomplete."""
        mock_autocomplete.return_value = [
            {"egid": 1, "full_address": "Bahnhofstrasse 1, 8001 Zürich"},
            {"egid": 2, "full_address": "Bahnhofstrasse 2, 8001 Zürich"},
        ]

        response = client.get("/api/v1/search/autocomplete/?q=Bahnhof")

        assert response.status_code == 200
        data = response.json()
        assert "suggestions" in data
        assert len(data["suggestions"]) == 2

    @patch("apps.search.services.SearchService.autocomplete")
    def test_autocomplete_limit(self, mock_autocomplete, client):
        """Test autocomplete with custom limit."""
        mock_autocomplete.return_value = [{"egid": i} for i in range(5)]

        response = client.get("/api/v1/search/autocomplete/?q=test&limit=5")

        assert response.status_code == 200
        data = response.json()
        assert len(data["suggestions"]) == 5

    def test_autocomplete_requires_query(self, client):
        """Test autocomplete requires query parameter."""
        response = client.get("/api/v1/search/autocomplete/")

        assert response.status_code == 422  # Validation error


class TestGeoRadiusSearchEndpoint:
    """Tests for GET /api/v1/search/buildings/radius/"""

    @patch("apps.search.services.SearchService.search_geo_radius")
    def test_geo_radius_search(self, mock_search, client):
        """Test geo radius search."""
        mock_search.return_value = {
            "hits": [
                {"egid": 1, "latitude": 47.377, "longitude": 8.54},
                {"egid": 2, "latitude": 47.378, "longitude": 8.541},
            ],
            "estimatedTotalHits": 2,
            "processingTimeMs": 10,
            "offset": 0,
            "limit": 20,
        }

        response = client.get(
            "/api/v1/search/buildings/radius/?lat=47.377&lng=8.54&radius=1000"
        )

        assert response.status_code == 200
        data = response.json()
        assert "hits" in data
        assert len(data["hits"]) == 2

    @patch("apps.search.services.SearchService.search_geo_radius")
    def test_geo_radius_with_filters(self, mock_search, client):
        """Test geo radius search with additional filters."""
        mock_search.return_value = {
            "hits": [{"egid": 1, "canton": "ZH"}],
            "estimatedTotalHits": 1,
            "processingTimeMs": 5,
            "offset": 0,
            "limit": 20,
        }

        response = client.get(
            "/api/v1/search/buildings/radius/?lat=47.377&lng=8.54&radius=500&canton=ZH"
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["hits"]) == 1

    def test_geo_radius_requires_coordinates(self, client):
        """Test geo radius requires lat, lng, and radius."""
        response = client.get("/api/v1/search/buildings/radius/?lat=47.377")

        assert response.status_code == 422  # Missing lng and radius

    @patch("apps.search.services.SearchService.search_geo_radius")
    def test_geo_radius_with_text_query(self, mock_search, client):
        """Test geo radius combined with text search."""
        mock_search.return_value = {
            "hits": [{"egid": 1, "full_address": "Bahnhofstrasse 1"}],
            "estimatedTotalHits": 1,
            "processingTimeMs": 8,
            "offset": 0,
            "limit": 20,
        }

        response = client.get(
            "/api/v1/search/buildings/radius/?lat=47.377&lng=8.54&radius=1000&q=Bahnhof"
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["hits"]) == 1


class TestGeoBboxSearchEndpoint:
    """Tests for GET /api/v1/search/buildings/bbox/"""

    @patch("apps.search.services.SearchService.search_geo_bbox")
    def test_geo_bbox_search(self, mock_search, client):
        """Test geo bounding box search."""
        mock_search.return_value = {
            "hits": [
                {"egid": 1, "latitude": 47.377, "longitude": 8.54},
                {"egid": 2, "latitude": 47.38, "longitude": 8.55},
            ],
            "estimatedTotalHits": 2,
            "processingTimeMs": 12,
            "offset": 0,
            "limit": 20,
        }

        response = client.get(
            "/api/v1/search/buildings/bbox/"
            "?top_left_lat=47.4&top_left_lng=8.5"
            "&bottom_right_lat=47.35&bottom_right_lng=8.6"
        )

        assert response.status_code == 200
        data = response.json()
        assert "hits" in data
        assert len(data["hits"]) == 2

    @patch("apps.search.services.SearchService.search_geo_bbox")
    def test_geo_bbox_with_filters(self, mock_search, client):
        """Test geo bbox with filters."""
        mock_search.return_value = {
            "hits": [{"egid": 1}],
            "estimatedTotalHits": 1,
            "processingTimeMs": 5,
            "offset": 0,
            "limit": 20,
        }

        response = client.get(
            "/api/v1/search/buildings/bbox/"
            "?top_left_lat=47.4&top_left_lng=8.5"
            "&bottom_right_lat=47.35&bottom_right_lng=8.6"
            "&status_code=1004"
        )

        assert response.status_code == 200

    def test_geo_bbox_requires_all_coordinates(self, client):
        """Test geo bbox requires all four coordinates."""
        response = client.get(
            "/api/v1/search/buildings/bbox/?top_left_lat=47.4&top_left_lng=8.5"
        )

        assert response.status_code == 422  # Missing bottom_right coords


class TestSearchFacetsEndpoint:
    """Tests for GET /api/v1/search/facets/"""

    @patch("apps.search.services.SearchService.search")
    def test_get_facets(self, mock_search, client):
        """Test getting facet distribution."""
        mock_search.return_value = {
            "hits": [],
            "estimatedTotalHits": 1000,
            "processingTimeMs": 5,
            "facetDistribution": {
                "canton": {"ZH": 500, "BE": 300, "GE": 200},
                "status_code": {"1004": 900, "1005": 100},
            },
        }

        response = client.get("/api/v1/search/facets/?facets=canton,status_code")

        assert response.status_code == 200
        data = response.json()
        assert "facets" in data
        assert "canton" in data["facets"]
        assert data["facets"]["canton"]["ZH"] == 500


class TestSearchHealthEndpoint:
    """Tests for GET /api/v1/search/health/"""

    def test_search_health_check(self, client):
        """Test search service health check."""
        response = client.get("/api/v1/search/health/")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"


@pytest.fixture
def client():
    """Django test client."""
    return Client()
