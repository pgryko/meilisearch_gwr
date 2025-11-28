"""
Tests for Buildings API endpoints.

TDD: Write tests first, then implement the API endpoints.
"""

from decimal import Decimal

import pytest
from django.test import Client

pytestmark = pytest.mark.django_db


class TestBuildingDetailEndpoint:
    """Tests for GET /api/v1/buildings/{egid}/"""

    def test_get_building_by_egid(self, client, building_factory, entrance_factory):
        """Test retrieving a building by its EGID."""
        building = building_factory(
            egid=12345678,
            canton="ZH",
            municipality_name="Zürich",
            construction_year=1990,
        )
        entrance_factory(
            building=building,
            street_name="Bahnhofstrasse",
            house_number="1",
            postal_code="8001",
        )

        response = client.get("/api/v1/buildings/12345678/")

        assert response.status_code == 200
        data = response.json()
        assert data["egid"] == 12345678
        assert data["canton"] == "ZH"
        assert data["municipality_name"] == "Zürich"
        assert data["construction_year"] == 1990

    def test_get_building_includes_address(
        self, client, building_factory, entrance_factory
    ):
        """Test that building response includes primary address."""
        building = building_factory(egid=12345679)
        entrance_factory(
            building=building,
            edid=0,
            street_name="Teststrasse",
            house_number="42",
            postal_code="8000",
            postal_locality="Zürich",
        )

        response = client.get("/api/v1/buildings/12345679/")

        assert response.status_code == 200
        data = response.json()
        assert "address" in data
        assert data["address"]["street_name"] == "Teststrasse"
        assert data["address"]["house_number"] == "42"
        assert data["address"]["postal_code"] == "8000"

    def test_get_building_includes_coordinates(self, client, building_factory):
        """Test that building response includes coordinates."""
        building_factory(
            egid=12345680,
            longitude=8.54,
            latitude=47.377,
            coord_east_lv95=Decimal("2683000.000"),
            coord_north_lv95=Decimal("1248000.000"),
        )

        response = client.get("/api/v1/buildings/12345680/")

        assert response.status_code == 200
        data = response.json()
        assert "coordinates" in data
        assert abs(data["coordinates"]["longitude"] - 8.54) < 0.001
        assert abs(data["coordinates"]["latitude"] - 47.377) < 0.001

    def test_get_building_not_found(self, client):
        """Test 404 response for non-existent building."""
        response = client.get("/api/v1/buildings/99999999/")

        assert response.status_code == 404

    def test_get_building_includes_entrances(
        self, client, building_factory, entrance_factory
    ):
        """Test that building can include all entrances."""
        building = building_factory(egid=12345681)
        entrance_factory(
            building=building, edid=0, street_name="Main St", house_number="1"
        )
        entrance_factory(
            building=building, edid=1, street_name="Main St", house_number="1A"
        )

        response = client.get("/api/v1/buildings/12345681/?include_entrances=true")

        assert response.status_code == 200
        data = response.json()
        assert "entrances" in data
        assert len(data["entrances"]) == 2

    def test_get_building_includes_dwellings(
        self, client, building_factory, dwelling_factory
    ):
        """Test that building can include dwellings."""
        building = building_factory(egid=12345682)
        dwelling_factory(building=building, ewid=1, room_count=3)
        dwelling_factory(building=building, ewid=2, room_count=4)

        response = client.get("/api/v1/buildings/12345682/?include_dwellings=true")

        assert response.status_code == 200
        data = response.json()
        assert "dwellings" in data
        assert len(data["dwellings"]) == 2


class TestBuildingListEndpoint:
    """Tests for GET /api/v1/buildings/"""

    def test_list_buildings_returns_paginated(self, client, building_factory):
        """Test that building list is paginated."""
        for i in range(25):
            building_factory(egid=10000000 + i)

        response = client.get("/api/v1/buildings/")

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "count" in data
        assert data["count"] == 25
        assert len(data["items"]) == 20  # Default page size

    def test_list_buildings_pagination_params(self, client, building_factory):
        """Test pagination with limit and offset."""
        for i in range(50):
            building_factory(egid=20000000 + i)

        response = client.get("/api/v1/buildings/?limit=10&offset=20")

        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 10

    def test_list_buildings_filter_by_canton(self, client, building_factory):
        """Test filtering buildings by canton."""
        building_factory(egid=30000001, canton="ZH")
        building_factory(egid=30000002, canton="ZH")
        building_factory(egid=30000003, canton="BE")

        response = client.get("/api/v1/buildings/?canton=ZH")

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2
        for item in data["items"]:
            assert item["canton"] == "ZH"

    def test_list_buildings_filter_by_municipality(self, client, building_factory):
        """Test filtering buildings by municipality ID."""
        building_factory(egid=40000001, municipality_id=261)
        building_factory(egid=40000002, municipality_id=261)
        building_factory(egid=40000003, municipality_id=351)

        response = client.get("/api/v1/buildings/?municipality_id=261")

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2

    def test_list_buildings_filter_by_construction_year_range(
        self, client, building_factory
    ):
        """Test filtering buildings by construction year range."""
        building_factory(egid=50000001, construction_year=1980)
        building_factory(egid=50000002, construction_year=2000)
        building_factory(egid=50000003, construction_year=2010)
        building_factory(egid=50000004, construction_year=2020)

        response = client.get(
            "/api/v1/buildings/?construction_year_min=1990&construction_year_max=2015"
        )

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2  # 2000 and 2010

    def test_list_buildings_filter_by_status(self, client, building_factory):
        """Test filtering buildings by status code."""
        building_factory(egid=60000001, status_code=1004)  # Existing
        building_factory(egid=60000002, status_code=1004)
        building_factory(egid=60000003, status_code=1005)  # Demolished

        response = client.get("/api/v1/buildings/?status_code=1004")

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2

    def test_list_buildings_filter_by_heating_system(self, client, building_factory):
        """Test filtering buildings by heating system."""
        building_factory(egid=70000001, heating_system_1_code=7410)  # Heat pump
        building_factory(egid=70000002, heating_system_1_code=7410)
        building_factory(egid=70000003, heating_system_1_code=7430)  # Gas

        response = client.get("/api/v1/buildings/?heating_system_1_code=7410")

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2

    def test_list_buildings_multiple_filters(self, client, building_factory):
        """Test applying multiple filters simultaneously."""
        building_factory(
            egid=80000001, canton="ZH", status_code=1004, construction_year=2010
        )
        building_factory(
            egid=80000002, canton="ZH", status_code=1004, construction_year=1990
        )
        building_factory(
            egid=80000003, canton="BE", status_code=1004, construction_year=2010
        )

        response = client.get(
            "/api/v1/buildings/?canton=ZH&status_code=1004&construction_year_min=2000"
        )

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 1

    def test_list_buildings_sort_by_construction_year(self, client, building_factory):
        """Test sorting buildings by construction year."""
        building_factory(egid=90000001, construction_year=2010)
        building_factory(egid=90000002, construction_year=1980)
        building_factory(egid=90000003, construction_year=2000)

        response = client.get("/api/v1/buildings/?sort=construction_year")

        assert response.status_code == 200
        data = response.json()
        years = [b["construction_year"] for b in data["items"]]
        assert years == sorted(years)

    def test_list_buildings_sort_descending(self, client, building_factory):
        """Test sorting buildings in descending order."""
        building_factory(egid=91000001, construction_year=2010)
        building_factory(egid=91000002, construction_year=1980)
        building_factory(egid=91000003, construction_year=2000)

        response = client.get("/api/v1/buildings/?sort=-construction_year")

        assert response.status_code == 200
        data = response.json()
        years = [b["construction_year"] for b in data["items"]]
        assert years == sorted(years, reverse=True)


class TestBuildingEntrancesEndpoint:
    """Tests for GET /api/v1/buildings/{egid}/entrances/"""

    def test_list_building_entrances(self, client, building_factory, entrance_factory):
        """Test listing entrances for a building."""
        building = building_factory(egid=11000001)
        entrance_factory(building=building, edid=0, street_name="Main St")
        entrance_factory(building=building, edid=1, street_name="Side St")

        response = client.get("/api/v1/buildings/11000001/entrances/")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2

    def test_list_entrances_building_not_found(self, client):
        """Test 404 for entrances of non-existent building."""
        response = client.get("/api/v1/buildings/99999999/entrances/")

        assert response.status_code == 404


class TestBuildingDwellingsEndpoint:
    """Tests for GET /api/v1/buildings/{egid}/dwellings/"""

    def test_list_building_dwellings(self, client, building_factory, dwelling_factory):
        """Test listing dwellings for a building."""
        building = building_factory(egid=12000001)
        dwelling_factory(building=building, ewid=1, room_count=2)
        dwelling_factory(building=building, ewid=2, room_count=3)
        dwelling_factory(building=building, ewid=3, room_count=4)

        response = client.get("/api/v1/buildings/12000001/dwellings/")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3

    def test_list_dwellings_building_not_found(self, client):
        """Test 404 for dwellings of non-existent building."""
        response = client.get("/api/v1/buildings/99999999/dwellings/")

        assert response.status_code == 404


class TestCodesEndpoint:
    """Tests for GET /api/v1/buildings/codes/"""

    def test_list_codes(self, client, code_factory):
        """Test listing all code types."""
        code_factory(code_type="GSTAT", code_value=1004, description_de="Bestehend")
        code_factory(code_type="GSTAT", code_value=1005, description_de="Abgebrochen")
        code_factory(code_type="GKAT", code_value=1020, description_de="Wohngebäude")

        response = client.get("/api/v1/buildings/codes/")

        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 3

    def test_list_codes_by_type(self, client, code_factory):
        """Test filtering codes by type."""
        code_factory(code_type="GSTAT", code_value=1004)
        code_factory(code_type="GSTAT", code_value=1005)
        code_factory(code_type="GKAT", code_value=1020)

        response = client.get("/api/v1/buildings/codes/?code_type=GSTAT")

        assert response.status_code == 200
        data = response.json()
        assert all(c["code_type"] == "GSTAT" for c in data)

    def test_get_code_description(self, client, code_factory):
        """Test getting a specific code's description."""
        code_factory(
            code_type="GSTAT",
            code_value=1004,
            description_de="Gebäude bestehend",
            description_fr="Bâtiment existant",
        )

        response = client.get("/api/v1/buildings/codes/GSTAT/1004/")

        assert response.status_code == 200
        data = response.json()
        assert data["description_de"] == "Gebäude bestehend"
        assert data["description_fr"] == "Bâtiment existant"


class TestBuildingStatsEndpoint:
    """Tests for GET /api/v1/buildings/stats/"""

    def test_get_building_stats(self, client, building_factory):
        """Test getting building statistics."""
        building_factory(egid=13000001, canton="ZH", status_code=1004)
        building_factory(egid=13000002, canton="ZH", status_code=1004)
        building_factory(egid=13000003, canton="BE", status_code=1004)

        response = client.get("/api/v1/buildings/stats/")

        assert response.status_code == 200
        data = response.json()
        assert "total_buildings" in data
        assert data["total_buildings"] >= 3

    def test_get_building_stats_by_canton(self, client, building_factory):
        """Test getting stats grouped by canton."""
        building_factory(egid=14000001, canton="ZH")
        building_factory(egid=14000002, canton="ZH")
        building_factory(egid=14000003, canton="BE")

        response = client.get("/api/v1/buildings/stats/?group_by=canton")

        assert response.status_code == 200
        data = response.json()
        assert "by_canton" in data


@pytest.fixture
def client():
    """Django test client."""
    return Client()


@pytest.fixture
def building_factory():
    """Return BuildingFactory."""
    from apps.buildings.tests.factories import BuildingFactory

    return BuildingFactory


@pytest.fixture
def entrance_factory():
    """Return EntranceFactory."""
    from apps.buildings.tests.factories import EntranceFactory

    return EntranceFactory


@pytest.fixture
def dwelling_factory():
    """Return DwellingFactory."""
    from apps.buildings.tests.factories import DwellingFactory

    return DwellingFactory


@pytest.fixture
def code_factory():
    """Return CodeFactory."""
    from apps.buildings.tests.factories import CodeFactory

    return CodeFactory
