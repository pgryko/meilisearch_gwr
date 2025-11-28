"""
Pytest fixtures for search app tests.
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
