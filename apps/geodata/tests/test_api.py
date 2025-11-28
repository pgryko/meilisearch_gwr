"""
Tests for Geodata API endpoints.

TDD: Write tests first, then implement the API endpoints.
"""

import pytest
from unittest.mock import patch
from django.test import Client
from decimal import Decimal

pytestmark = pytest.mark.django_db


class TestCoordinateTransformEndpoint:
    """Tests for POST /api/v1/geo/transform/"""

    def test_transform_lv95_to_wgs84(self, client):
        """Test transforming LV95 coordinates to WGS84."""
        response = client.post(
            "/api/v1/geo/transform/",
            data={
                "east": 2683000.0,
                "north": 1248000.0,
                "source_crs": "lv95",
                "target_crs": "wgs84",
            },
            content_type="application/json",
        )

        assert response.status_code == 200
        data = response.json()
        assert "latitude" in data
        assert "longitude" in data
        # Approximate expected values for Zurich area
        assert 47.0 < data["latitude"] < 48.0
        assert 8.0 < data["longitude"] < 9.0

    def test_transform_wgs84_to_lv95(self, client):
        """Test transforming WGS84 coordinates to LV95."""
        response = client.post(
            "/api/v1/geo/transform/",
            data={
                "latitude": 47.377,
                "longitude": 8.54,
                "source_crs": "wgs84",
                "target_crs": "lv95",
            },
            content_type="application/json",
        )

        assert response.status_code == 200
        data = response.json()
        assert "east" in data
        assert "north" in data
        # LV95 coordinates should be in Swiss range
        assert 2600000 < data["east"] < 2700000
        assert 1200000 < data["north"] < 1300000

    def test_transform_invalid_source_crs(self, client):
        """Test error on invalid source CRS."""
        response = client.post(
            "/api/v1/geo/transform/",
            data={
                "east": 2683000.0,
                "north": 1248000.0,
                "source_crs": "invalid",
                "target_crs": "wgs84",
            },
            content_type="application/json",
        )

        assert response.status_code == 422


class TestBuildingsInRadiusEndpoint:
    """Tests for GET /api/v1/geo/buildings/radius/"""

    def test_get_buildings_in_radius_wgs84(self, client, building_factory):
        """Test finding buildings within radius using WGS84 coordinates."""
        # Create buildings at known locations
        building_factory(egid=1, latitude=47.377, longitude=8.54)
        building_factory(egid=2, latitude=47.378, longitude=8.541)
        building_factory(egid=3, latitude=47.5, longitude=8.8)  # Far away

        response = client.get(
            "/api/v1/geo/buildings/radius/?lat=47.377&lng=8.54&radius=500"
        )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        # Only nearby buildings should be returned
        egids = [b["egid"] for b in data["items"]]
        assert 1 in egids
        assert 2 in egids
        assert 3 not in egids

    def test_get_buildings_in_radius_lv95(self, client, building_factory):
        """Test finding buildings using LV95 coordinates."""
        building_factory(
            egid=1,
            coord_east_lv95=Decimal("2683000.000"),
            coord_north_lv95=Decimal("1248000.000"),
        )

        response = client.get(
            "/api/v1/geo/buildings/radius/"
            "?east=2683000&north=1248000&radius=500&crs=lv95"
        )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data

    def test_get_buildings_in_radius_includes_distance(self, client, building_factory):
        """Test that response includes distance to each building."""
        building_factory(egid=1, latitude=47.377, longitude=8.54)

        response = client.get(
            "/api/v1/geo/buildings/radius/?lat=47.377&lng=8.54&radius=100"
        )

        assert response.status_code == 200
        data = response.json()
        if data["items"]:
            assert "distance_meters" in data["items"][0]


class TestBuildingsInBboxEndpoint:
    """Tests for GET /api/v1/geo/buildings/bbox/"""

    def test_get_buildings_in_bbox(self, client, building_factory):
        """Test finding buildings within bounding box."""
        # Inside bbox
        building_factory(egid=1, latitude=47.377, longitude=8.54)
        building_factory(egid=2, latitude=47.38, longitude=8.55)
        # Outside bbox
        building_factory(egid=3, latitude=48.0, longitude=9.0)

        response = client.get(
            "/api/v1/geo/buildings/bbox/"
            "?min_lat=47.35&min_lng=8.5&max_lat=47.4&max_lng=8.6"
        )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        egids = [b["egid"] for b in data["items"]]
        assert 1 in egids
        assert 2 in egids
        assert 3 not in egids

    def test_get_buildings_in_bbox_paginated(self, client, building_factory):
        """Test bounding box search with pagination."""
        for i in range(30):
            building_factory(egid=i + 1, latitude=47.377 + i * 0.001, longitude=8.54)

        response = client.get(
            "/api/v1/geo/buildings/bbox/"
            "?min_lat=47.0&min_lng=8.0&max_lat=48.0&max_lng=9.0"
            "&limit=10&offset=0"
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 10
        assert "count" in data


class TestNearestBuildingEndpoint:
    """Tests for GET /api/v1/geo/buildings/nearest/"""

    def test_get_nearest_building(self, client, building_factory):
        """Test finding nearest building to a point."""
        building_factory(egid=1, latitude=47.377, longitude=8.54)
        building_factory(egid=2, latitude=47.378, longitude=8.541)  # Closer
        building_factory(egid=3, latitude=47.5, longitude=8.8)  # Far

        response = client.get(
            "/api/v1/geo/buildings/nearest/?lat=47.3785&lng=8.5415"
        )

        assert response.status_code == 200
        data = response.json()
        assert data["egid"] == 2  # Should be the nearest
        assert "distance_meters" in data

    def test_get_nearest_buildings_multiple(self, client, building_factory):
        """Test finding multiple nearest buildings."""
        for i in range(10):
            building_factory(egid=i + 1, latitude=47.377 + i * 0.001, longitude=8.54)

        response = client.get(
            "/api/v1/geo/buildings/nearest/?lat=47.377&lng=8.54&limit=5"
        )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert len(data["items"]) == 5


class TestMunicipalityBoundariesEndpoint:
    """Tests for GET /api/v1/geo/municipalities/{municipality_id}/"""

    def test_get_municipality_info(self, client, building_factory):
        """Test getting municipality information."""
        building_factory(egid=1, municipality_id=261, municipality_name="Zürich")
        building_factory(egid=2, municipality_id=261, municipality_name="Zürich")

        response = client.get("/api/v1/geo/municipalities/261/")

        assert response.status_code == 200
        data = response.json()
        assert data["municipality_id"] == 261
        assert "building_count" in data

    def test_get_municipality_not_found(self, client):
        """Test 404 for non-existent municipality."""
        response = client.get("/api/v1/geo/municipalities/99999/")

        assert response.status_code == 404


class TestCantonBuildingsEndpoint:
    """Tests for GET /api/v1/geo/cantons/{canton}/buildings/"""

    def test_list_canton_buildings(self, client, building_factory):
        """Test listing buildings in a canton."""
        building_factory(egid=1, canton="ZH")
        building_factory(egid=2, canton="ZH")
        building_factory(egid=3, canton="BE")

        response = client.get("/api/v1/geo/cantons/ZH/buildings/")

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert all(b["canton"] == "ZH" for b in data["items"])

    def test_list_canton_buildings_with_bbox(self, client, building_factory):
        """Test listing canton buildings within bbox."""
        building_factory(egid=1, canton="ZH", latitude=47.377, longitude=8.54)
        building_factory(egid=2, canton="ZH", latitude=48.0, longitude=9.0)

        response = client.get(
            "/api/v1/geo/cantons/ZH/buildings/"
            "?min_lat=47.0&min_lng=8.0&max_lat=47.5&max_lng=8.7"
        )

        assert response.status_code == 200
        data = response.json()
        egids = [b["egid"] for b in data["items"]]
        assert 1 in egids
        assert 2 not in egids


class TestGeoHealthEndpoint:
    """Tests for GET /api/v1/geo/health/"""

    def test_geo_health_check(self, client):
        """Test geodata service health check."""
        response = client.get("/api/v1/geo/health/")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"


@pytest.fixture
def client():
    """Django test client."""
    return Client()


@pytest.fixture
def building_factory():
    """Return BuildingFactory."""
    from apps.buildings.tests.factories import BuildingFactory
    return BuildingFactory
