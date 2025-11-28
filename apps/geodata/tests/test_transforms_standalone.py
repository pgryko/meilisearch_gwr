"""
Standalone tests for coordinate transformation (no Django required).

Run with: uv run python -m pytest apps/geodata/tests/test_transforms_standalone.py -v
"""

import os
import sys

import pytest
from hypothesis import given, settings
from hypothesis.strategies import floats

# Add project root to path
sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
)

from apps.geodata.transforms import (
    is_valid_lv95,
    is_valid_wgs84_switzerland,
    lv95_to_wgs84,
    transform_building_coordinates,
    wgs84_to_lv95,
)


class TestLV95ToWGS84:
    """Test LV95 to WGS84 coordinate transformation."""

    def test_bern_coordinates(self):
        """Test transformation of Bern Bundesplatz coordinates."""
        lng, lat = lv95_to_wgs84(2600000.0, 1200000.0)
        assert abs(lng - 7.4474) < 0.02
        assert abs(lat - 46.9480) < 0.02

    def test_zurich_coordinates(self):
        """Test transformation of Zürich HB coordinates."""
        lng, lat = lv95_to_wgs84(2683000.0, 1248000.0)
        assert abs(lng - 8.54) < 0.02
        assert abs(lat - 47.377) < 0.02

    def test_geneva_coordinates(self):
        """Test transformation of Geneva coordinates."""
        lng, lat = lv95_to_wgs84(2500500.0, 1118000.0)
        assert abs(lng - 6.14) < 0.02
        assert abs(lat - 46.20) < 0.02

    def test_returns_tuple(self):
        """Test that function returns a tuple of (lng, lat)."""
        result = lv95_to_wgs84(2600000.0, 1200000.0)
        assert isinstance(result, tuple)
        assert len(result) == 2
        assert isinstance(result[0], float)
        assert isinstance(result[1], float)

    def test_sample_gwr_building(self):
        """Test with actual GWR building coordinates."""
        # From data: EGID 11513432
        east = 2679647.268
        north = 1237500.347
        lng, lat = lv95_to_wgs84(east, north)
        # Should be in valid Swiss WGS84 range
        assert 5.9 < lng < 10.5
        assert 45.8 < lat < 47.9


class TestWGS84ToLV95:
    """Test WGS84 to LV95 coordinate transformation."""

    def test_bern_coordinates(self):
        """Test transformation of Bern WGS84 coordinates."""
        east, north = wgs84_to_lv95(7.4474, 46.9480)
        assert abs(east - 2600000) < 1000
        assert abs(north - 1200000) < 1000

    def test_zurich_coordinates(self):
        """Test transformation of Zürich WGS84 coordinates."""
        east, north = wgs84_to_lv95(8.54, 47.377)
        assert abs(east - 2683000) < 2000
        assert abs(north - 1248000) < 2000

    def test_returns_tuple(self):
        """Test that function returns a tuple of (east, north)."""
        result = wgs84_to_lv95(7.4474, 46.9480)
        assert isinstance(result, tuple)
        assert len(result) == 2


class TestRoundTrip:
    """Test round-trip transformation accuracy."""

    def test_bern_roundtrip(self):
        """Test LV95 -> WGS84 -> LV95 returns original coordinates."""
        east_orig, north_orig = 2600000.0, 1200000.0
        lng, lat = lv95_to_wgs84(east_orig, north_orig)
        east_back, north_back = wgs84_to_lv95(lng, lat)
        assert abs(east_back - east_orig) < 1.0
        assert abs(north_back - north_orig) < 1.0

    def test_zurich_roundtrip(self):
        """Test Zürich coordinates roundtrip."""
        east_orig, north_orig = 2683000.0, 1248000.0
        lng, lat = lv95_to_wgs84(east_orig, north_orig)
        east_back, north_back = wgs84_to_lv95(lng, lat)
        assert abs(east_back - east_orig) < 1.0
        assert abs(north_back - north_orig) < 1.0

    @given(
        east=floats(min_value=2485000, max_value=2833000, allow_nan=False),
        north=floats(min_value=1075000, max_value=1295000, allow_nan=False),
    )
    @settings(max_examples=50)
    def test_roundtrip_property_based(self, east, north):
        """Property-based test for round-trip accuracy."""
        lng, lat = lv95_to_wgs84(east, north)
        east_back, north_back = wgs84_to_lv95(lng, lat)
        assert abs(east_back - east) < 1.0
        assert abs(north_back - north) < 1.0


class TestValidation:
    """Test coordinate validation functions."""

    def test_valid_lv95(self):
        """Test valid LV95 coordinates."""
        assert is_valid_lv95(2600000.0, 1200000.0)
        assert is_valid_lv95(2683000.0, 1248000.0)

    def test_invalid_lv95(self):
        """Test invalid LV95 coordinates."""
        assert not is_valid_lv95(0.0, 0.0)
        assert not is_valid_lv95(None, 1200000.0)
        assert not is_valid_lv95(2600000.0, None)

    def test_valid_wgs84_switzerland(self):
        """Test valid Swiss WGS84 coordinates."""
        assert is_valid_wgs84_switzerland(7.4474, 46.9480)
        assert is_valid_wgs84_switzerland(8.54, 47.377)

    def test_invalid_wgs84_switzerland(self):
        """Test coordinates outside Switzerland."""
        assert not is_valid_wgs84_switzerland(0.0, 0.0)
        assert not is_valid_wgs84_switzerland(2.35, 48.86)  # Paris


class TestBuildingCoordinates:
    """Test the transform_building_coordinates helper."""

    def test_valid_coordinates(self):
        """Test with valid GWR coordinates."""
        result = transform_building_coordinates("2679647.268", "1237500.347")
        assert result is not None
        lng, lat = result
        assert 5.9 < lng < 10.5
        assert 45.8 < lat < 47.9

    def test_none_coordinates(self):
        """Test with None coordinates."""
        assert transform_building_coordinates(None, "1237500.347") is None
        assert transform_building_coordinates("2679647.268", None) is None
        assert transform_building_coordinates(None, None) is None

    def test_invalid_coordinates(self):
        """Test with invalid coordinates."""
        assert transform_building_coordinates("0", "0") is None


class TestStringInput:
    """Test handling of string inputs from SQLite."""

    def test_string_lv95(self):
        """Test string inputs are converted."""
        lng, lat = lv95_to_wgs84("2600000.0", "1200000.0")
        assert isinstance(lng, float)
        assert isinstance(lat, float)

    def test_string_wgs84(self):
        """Test string WGS84 inputs."""
        east, north = wgs84_to_lv95("7.4474", "46.9480")
        assert isinstance(east, float)
        assert isinstance(north, float)


class TestEdgeCases:
    """Test edge cases."""

    def test_none_raises_error(self):
        """Test None inputs raise appropriate errors."""
        with pytest.raises((TypeError, ValueError)):
            lv95_to_wgs84(None, 1200000.0)

    def test_swiss_corners(self):
        """Test all corners of Switzerland."""
        corners = [
            (2485000.0, 1075000.0),  # SW
            (2833000.0, 1075000.0),  # SE
            (2485000.0, 1295000.0),  # NW
            (2833000.0, 1295000.0),  # NE
        ]
        for east, north in corners:
            lng, lat = lv95_to_wgs84(east, north)
            assert 5.5 < lng < 11.0
            assert 45.5 < lat < 48.0
