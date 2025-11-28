"""
Tests for Building, Entrance, Dwelling, and Code models.

TDD: Write tests first, then implement the models.
"""

from decimal import Decimal

import pytest

# Tests are designed to run without PostGIS - model logic only
pytestmark = pytest.mark.django_db


class TestBuildingModel:
    """Tests for the Building model."""

    def test_building_creation_with_required_fields(self, building_factory):
        """Test creating a building with all required fields."""
        building = building_factory()

        assert building.egid is not None
        assert building.canton is not None
        assert building.municipality_id is not None
        assert building.municipality_name is not None
        assert building.status_code is not None
        assert building.category_code is not None

    def test_building_str_representation(self, building_factory):
        """Test string representation of building."""
        building = building_factory(
            egid=12345678,
            municipality_name="Zürich",
        )

        assert "12345678" in str(building)

    def test_building_coordinates_lv95(self, building_factory):
        """Test LV95 coordinates are stored correctly."""
        building = building_factory(
            coord_east_lv95=Decimal("2679647.268"),
            coord_north_lv95=Decimal("1237500.347"),
        )

        assert building.coord_east_lv95 == Decimal("2679647.268")
        assert building.coord_north_lv95 == Decimal("1237500.347")

    def test_building_coordinates_wgs84(self, building_factory):
        """Test WGS84 coordinates are stored."""
        building = building_factory(
            longitude=8.4872,
            latitude=47.2654,
        )

        assert abs(building.longitude - 8.4872) < 0.0001
        assert abs(building.latitude - 47.2654) < 0.0001

    def test_building_optional_fields(self, building_factory):
        """Test optional fields can be null."""
        building = building_factory(
            construction_year=None,
            area_m2=None,
            floors=None,
        )

        assert building.construction_year is None
        assert building.area_m2 is None
        assert building.floors is None

    def test_building_energy_fields(self, building_factory):
        """Test energy-related fields."""
        building = building_factory(
            heating_system_1_code=7410,  # Heat pump
            energy_source_1_code=7511,  # Ambient heat
        )

        assert building.heating_system_1_code == 7410
        assert building.energy_source_1_code == 7511

    def test_building_dwelling_count(self, building_factory):
        """Test dwelling count field."""
        building = building_factory(dwelling_count=5)

        assert building.dwelling_count == 5

    def test_building_unique_egid(self, building_factory):
        """Test that EGID must be unique."""
        building_factory(egid=99999999)

        with pytest.raises(Exception):  # IntegrityError
            building_factory(egid=99999999)


class TestEntranceModel:
    """Tests for the Entrance model."""

    def test_entrance_creation(self, entrance_factory, building_factory):
        """Test creating an entrance linked to a building."""
        building = building_factory()
        entrance = entrance_factory(building=building, edid=0)

        assert entrance.building == building
        assert entrance.edid == 0

    def test_entrance_address_fields(self, entrance_factory, building_factory):
        """Test entrance address fields."""
        building = building_factory()
        entrance = entrance_factory(
            building=building,
            house_number="20",
            street_name="Grossholzerstrasse",
            postal_code="8910",
            postal_locality="Affoltern am Albis",
        )

        assert entrance.house_number == "20"
        assert entrance.street_name == "Grossholzerstrasse"
        assert entrance.postal_code == "8910"
        assert entrance.postal_locality == "Affoltern am Albis"

    def test_entrance_str_representation(self, entrance_factory, building_factory):
        """Test string representation of entrance."""
        building = building_factory(egid=12345678)
        entrance = entrance_factory(
            building=building,
            street_name="Bahnhofstrasse",
            house_number="1",
        )

        result = str(entrance)
        assert "Bahnhofstrasse" in result or "1" in result

    def test_entrance_unique_together_egid_edid(
        self, entrance_factory, building_factory
    ):
        """Test that (building, edid) must be unique."""
        building = building_factory()
        entrance_factory(building=building, edid=0)

        with pytest.raises(Exception):  # IntegrityError
            entrance_factory(building=building, edid=0)

    def test_entrance_full_address_property(self, entrance_factory, building_factory):
        """Test full address property."""
        building = building_factory()
        entrance = entrance_factory(
            building=building,
            street_name="Bahnhofstrasse",
            house_number="1",
            postal_code="8001",
            postal_locality="Zürich",
        )

        full_address = entrance.full_address
        assert "Bahnhofstrasse" in full_address
        assert "1" in full_address
        assert "8001" in full_address
        assert "Zürich" in full_address


class TestDwellingModel:
    """Tests for the Dwelling model."""

    def test_dwelling_creation(self, dwelling_factory, building_factory):
        """Test creating a dwelling linked to a building."""
        building = building_factory()
        dwelling = dwelling_factory(building=building, ewid=1)

        assert dwelling.building == building
        assert dwelling.ewid == 1

    def test_dwelling_attributes(self, dwelling_factory, building_factory):
        """Test dwelling attributes."""
        building = building_factory()
        dwelling = dwelling_factory(
            building=building,
            floor_code=3100,  # Ground floor
            area_m2=85,
            room_count=4,
        )

        assert dwelling.floor_code == 3100
        assert dwelling.area_m2 == 85
        assert dwelling.room_count == 4

    def test_dwelling_str_representation(self, dwelling_factory, building_factory):
        """Test string representation of dwelling."""
        building = building_factory(egid=12345678)
        dwelling = dwelling_factory(
            building=building,
            ewid=1,
            room_count=3,
        )

        result = str(dwelling)
        # Should contain some identifying info
        assert "12345678" in result or "1" in result

    def test_dwelling_unique_together_egid_ewid(
        self, dwelling_factory, building_factory
    ):
        """Test that (building, ewid) must be unique."""
        building = building_factory()
        dwelling_factory(building=building, ewid=1)

        with pytest.raises(Exception):  # IntegrityError
            dwelling_factory(building=building, ewid=1)

    def test_dwelling_optional_entrance_reference(
        self, dwelling_factory, building_factory
    ):
        """Test dwelling can reference an entrance."""
        building = building_factory()
        dwelling = dwelling_factory(building=building, edid=0)

        assert dwelling.edid == 0


class TestCodeModel:
    """Tests for the Code reference model."""

    def test_code_creation(self, code_factory):
        """Test creating a code reference."""
        code = code_factory(
            code_type="GSTAT",
            code_value=1004,
            description_de="Gebäude bestehend",
        )

        assert code.code_type == "GSTAT"
        assert code.code_value == 1004
        assert code.description_de == "Gebäude bestehend"

    def test_code_multilingual_descriptions(self, code_factory):
        """Test code with multilingual descriptions."""
        code = code_factory(
            code_type="GKAT",
            code_value=1020,
            description_de="Mit Wohnnutzung",
            description_fr="Avec habitation",
            description_it="Con abitazione",
        )

        assert code.description_de == "Mit Wohnnutzung"
        assert code.description_fr == "Avec habitation"
        assert code.description_it == "Con abitazione"

    def test_code_str_representation(self, code_factory):
        """Test string representation of code."""
        code = code_factory(
            code_type="GSTAT",
            code_value=1004,
            description_de="Bestehend",
        )

        result = str(code)
        assert "GSTAT" in result or "1004" in result

    def test_code_unique_together_type_value(self, code_factory):
        """Test that (code_type, code_value) must be unique."""
        code_factory(code_type="GSTAT", code_value=1004)

        with pytest.raises(Exception):  # IntegrityError
            code_factory(code_type="GSTAT", code_value=1004)

    def test_code_lookup_by_type(self, code_factory):
        """Test looking up codes by type."""
        code_factory(code_type="GSTAT", code_value=1001)
        code_factory(code_type="GSTAT", code_value=1004)
        code_factory(code_type="GKAT", code_value=1020)

        from apps.buildings.models import Code

        gstat_codes = Code.objects.filter(code_type="GSTAT")
        assert gstat_codes.count() == 2


class TestBuildingRelations:
    """Tests for building relationships."""

    def test_building_entrances_relation(self, building_factory, entrance_factory):
        """Test accessing entrances from building."""
        building = building_factory()
        entrance_factory(building=building, edid=0)
        entrance_factory(building=building, edid=1)

        assert building.entrances.count() == 2

    def test_building_dwellings_relation(self, building_factory, dwelling_factory):
        """Test accessing dwellings from building."""
        building = building_factory()
        dwelling_factory(building=building, ewid=1)
        dwelling_factory(building=building, ewid=2)
        dwelling_factory(building=building, ewid=3)

        assert building.dwellings.count() == 3

    def test_cascade_delete_entrances(self, building_factory, entrance_factory):
        """Test that entrances are deleted when building is deleted."""
        building = building_factory()
        entrance_factory(building=building, edid=0)
        entrance_factory(building=building, edid=1)

        from apps.buildings.models import Entrance

        building.delete()
        assert Entrance.objects.count() == 0

    def test_cascade_delete_dwellings(self, building_factory, dwelling_factory):
        """Test that dwellings are deleted when building is deleted."""
        building = building_factory()
        dwelling_factory(building=building, ewid=1)

        from apps.buildings.models import Dwelling

        building.delete()
        assert Dwelling.objects.count() == 0
