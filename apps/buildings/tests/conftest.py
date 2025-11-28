"""
Pytest fixtures for buildings app tests.
"""

import pytest

from apps.buildings.tests.factories import (
    BuildingFactory,
    CodeFactory,
    DwellingFactory,
    EntranceFactory,
)


@pytest.fixture
def building_factory():
    """Return the BuildingFactory class."""
    return BuildingFactory


@pytest.fixture
def entrance_factory():
    """Return the EntranceFactory class."""
    return EntranceFactory


@pytest.fixture
def dwelling_factory():
    """Return the DwellingFactory class."""
    return DwellingFactory


@pytest.fixture
def code_factory():
    """Return the CodeFactory class."""
    return CodeFactory


@pytest.fixture
def sample_building(building_factory):
    """Create a sample building for testing."""
    return building_factory(
        egid=11513432,
        canton="ZH",
        municipality_id=1,
        municipality_name="Aeugst am Albis",
        status_code=1004,
        category_code=1020,
        construction_year=2000,
        area_m2=166,
        floors=3,
        dwelling_count=2,
    )


@pytest.fixture
def sample_entrance(entrance_factory, sample_building):
    """Create a sample entrance for testing."""
    return entrance_factory(
        building=sample_building,
        edid=0,
        house_number="20",
        street_name="Grossholzerstrasse",
        postal_code="8910",
        postal_locality="Affoltern am Albis",
    )


@pytest.fixture
def sample_dwelling(dwelling_factory, sample_building):
    """Create a sample dwelling for testing."""
    return dwelling_factory(
        building=sample_building,
        ewid=1,
        floor_code=3100,
        area_m2=80,
        room_count=3,
    )
