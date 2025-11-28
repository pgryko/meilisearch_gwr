"""
Pytest configuration and fixtures for GWR microservice tests.
"""

import os

import pytest

# Set Django settings before importing anything else
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")


@pytest.fixture(scope="session")
def django_db_setup():
    """Configure database for testing."""
    pass


@pytest.fixture
def sample_lv95_coordinates():
    """Sample Swiss LV95 coordinates for testing."""
    return [
        # Bern (Bundesplatz)
        {"east": 2600000.0, "north": 1200000.0, "name": "Bern"},
        # Zürich (Hauptbahnhof)
        {"east": 2683000.0, "north": 1248000.0, "name": "Zürich"},
        # Geneva (Jet d'eau)
        {"east": 2500500.0, "north": 1118000.0, "name": "Geneva"},
        # Lugano
        {"east": 2717500.0, "north": 1095500.0, "name": "Lugano"},
        # Edge case: minimum valid Swiss coordinates
        {"east": 2485000.0, "north": 1075000.0, "name": "SW Corner"},
        # Edge case: maximum valid Swiss coordinates
        {"east": 2833000.0, "north": 1295000.0, "name": "NE Corner"},
    ]


@pytest.fixture
def sample_wgs84_coordinates():
    """Sample WGS84 coordinates (approximate) for testing."""
    return [
        {"lng": 7.4474, "lat": 46.9480, "name": "Bern"},
        {"lng": 8.5400, "lat": 47.3769, "name": "Zürich"},
        {"lng": 6.1432, "lat": 46.2044, "name": "Geneva"},
        {"lng": 8.9511, "lat": 46.0037, "name": "Lugano"},
    ]


@pytest.fixture
def sample_building_data():
    """Sample building data from GWR for testing."""
    return {
        "EGID": 11513432,
        "GDEKT": "ZH",
        "GGDENR": "1",
        "GGDENAME": "Aeugst am Albis",
        "GKODE": "2679647.268",
        "GKODN": "1237500.347",
        "GSTAT": "1004",
        "GKAT": "1020",
        "GBAUJ": "2000",
        "GAREA": "166",
        "GASTW": "3",
        "GANZWHG": "2",
        "GWAERZH1": "7410",
        "GENH1": "7511",
    }


@pytest.fixture
def sample_entrance_data():
    """Sample entrance data from GWR for testing."""
    return {
        "EGID": "1",
        "EDID": "0",
        "EGAID": "100000334",
        "DEINR": "20",
        "STRNAME": "Grossholzerstrasse",
        "DPLZ4": "8910",
        "DPLZNAME": "Affoltern am Albis",
    }


@pytest.fixture
def sample_dwelling_data():
    """Sample dwelling data from GWR for testing."""
    return {
        "EGID": "1",
        "EWID": "1",
        "EDID": "0",
        "WSTWK": "3100",
        "WAREA": "40",
        "WAZIM": "1",
        "WSTAT": "3004",
    }
