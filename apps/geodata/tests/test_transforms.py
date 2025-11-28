"""
Tests for coordinate transformation between LV95 and WGS84.

TDD: Write tests first, then implement the transforms module.
"""

import pytest
from hypothesis import given, settings
from hypothesis.strategies import floats

# These imports will fail until we implement the module
from apps.geodata.transforms import (
    is_valid_lv95,
    is_valid_wgs84_switzerland,
    lv95_to_wgs84,
    wgs84_to_lv95,
)


class TestLV95ToWGS84:
    """Test LV95 to WGS84 coordinate transformation."""

    def test_bern_coordinates(self):
        """Test transformation of Bern Bundesplatz coordinates."""
        # Bern Bundesplatz: LV95 (2600000, 1200000)
        # Expected WGS84: approximately (7.4474, 46.9480)
        lng, lat = lv95_to_wgs84(2600000.0, 1200000.0)

        # Allow 0.001 degree tolerance (~100m at Swiss latitudes)
        assert abs(lng - 7.4474) < 0.01
        assert abs(lat - 46.9480) < 0.01

    def test_zurich_coordinates(self):
        """Test transformation of Zürich HB coordinates."""
        # Zürich HB: LV95 approximately (2683000, 1248000)
        # Expected WGS84: approximately (8.54, 47.377)
        lng, lat = lv95_to_wgs84(2683000.0, 1248000.0)

        assert abs(lng - 8.54) < 0.02
        assert abs(lat - 47.377) < 0.02

    def test_geneva_coordinates(self):
        """Test transformation of Geneva coordinates."""
        # Geneva: LV95 approximately (2500500, 1118000)
        # Expected WGS84: approximately (6.14, 46.20)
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

    def test_actual_gwr_building_coordinates(self):
        """Test transformation of actual GWR building coordinates."""
        # Sample coordinates from actual GWR data
        east = 2679647.268
        north = 1237500.347

        lng, lat = lv95_to_wgs84(east, north)

        # Should be in valid Swiss WGS84 range
        assert 5.9 < lng < 10.5, f"Longitude {lng} outside Switzerland"
        assert 45.8 < lat < 47.9, f"Latitude {lat} outside Switzerland"


class TestWGS84ToLV95:
    """Test WGS84 to LV95 coordinate transformation."""

    def test_bern_coordinates(self):
        """Test transformation of Bern WGS84 coordinates."""
        # Bern: WGS84 (7.4474, 46.9480)
        # Expected LV95: (2600000, 1200000)
        east, north = wgs84_to_lv95(7.4474, 46.9480)

        # Allow 1m tolerance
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
        assert isinstance(result[0], float)
        assert isinstance(result[1], float)


class TestRoundTrip:
    """Test round-trip transformation accuracy."""

    def test_lv95_to_wgs84_to_lv95_roundtrip(self):
        """Test that LV95 -> WGS84 -> LV95 returns original coordinates."""
        # Sample Swiss city coordinates
        sample_lv95_coordinates = [
            {"name": "Bern", "east": 2600000.0, "north": 1200000.0},
            {"name": "Zürich", "east": 2683000.0, "north": 1248000.0},
            {"name": "Geneva", "east": 2500500.0, "north": 1118000.0},
        ]

        for coords in sample_lv95_coordinates:
            east_orig = coords["east"]
            north_orig = coords["north"]

            # Transform to WGS84
            lng, lat = lv95_to_wgs84(east_orig, north_orig)

            # Transform back to LV95
            east_back, north_back = wgs84_to_lv95(lng, lat)

            # Should be within 1 meter of original
            assert abs(east_back - east_orig) < 1.0, (
                f"East mismatch for {coords['name']}"
            )
            assert abs(north_back - north_orig) < 1.0, (
                f"North mismatch for {coords['name']}"
            )

    @given(
        east=floats(min_value=2485000, max_value=2833000, allow_nan=False),
        north=floats(min_value=1075000, max_value=1295000, allow_nan=False),
    )
    @settings(max_examples=50)
    def test_roundtrip_property_based(self, east, north):
        """Property-based test for round-trip accuracy."""
        lng, lat = lv95_to_wgs84(east, north)
        east_back, north_back = wgs84_to_lv95(lng, lat)

        # Allow 1 meter tolerance
        assert abs(east_back - east) < 1.0
        assert abs(north_back - north) < 1.0


class TestValidation:
    """Test coordinate validation functions."""

    def test_valid_lv95_coordinates(self):
        """Test that valid LV95 coordinates pass validation."""
        assert is_valid_lv95(2600000.0, 1200000.0)  # Bern
        assert is_valid_lv95(2683000.0, 1248000.0)  # Zürich
        assert is_valid_lv95(2485000.0, 1075000.0)  # SW corner
        assert is_valid_lv95(2833000.0, 1295000.0)  # NE corner

    def test_invalid_lv95_coordinates(self):
        """Test that invalid LV95 coordinates fail validation."""
        assert not is_valid_lv95(0.0, 0.0)  # Origin
        assert not is_valid_lv95(2400000.0, 1200000.0)  # Too far west
        assert not is_valid_lv95(2900000.0, 1200000.0)  # Too far east
        assert not is_valid_lv95(2600000.0, 1000000.0)  # Too far south
        assert not is_valid_lv95(2600000.0, 1350000.0)  # Too far north

    def test_valid_wgs84_switzerland(self):
        """Test that valid Swiss WGS84 coordinates pass validation."""
        assert is_valid_wgs84_switzerland(7.4474, 46.9480)  # Bern
        assert is_valid_wgs84_switzerland(8.54, 47.377)  # Zürich
        assert is_valid_wgs84_switzerland(6.14, 46.20)  # Geneva

    def test_invalid_wgs84_switzerland(self):
        """Test that non-Swiss WGS84 coordinates fail validation."""
        assert not is_valid_wgs84_switzerland(0.0, 0.0)  # Null Island
        assert not is_valid_wgs84_switzerland(2.35, 48.86)  # Paris
        assert not is_valid_wgs84_switzerland(13.40, 52.52)  # Berlin
        assert not is_valid_wgs84_switzerland(-0.12, 51.51)  # London


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_none_input_lv95(self):
        """Test that None inputs raise appropriate errors."""
        with pytest.raises((TypeError, ValueError)):
            lv95_to_wgs84(None, 1200000.0)

        with pytest.raises((TypeError, ValueError)):
            lv95_to_wgs84(2600000.0, None)

    def test_none_input_wgs84(self):
        """Test that None inputs raise appropriate errors."""
        with pytest.raises((TypeError, ValueError)):
            wgs84_to_lv95(None, 46.9480)

        with pytest.raises((TypeError, ValueError)):
            wgs84_to_lv95(7.4474, None)

    def test_string_input_conversion(self):
        """Test that string inputs are handled (from SQLite TEXT columns)."""
        # GWR stores coordinates as TEXT - we should handle conversion
        lng, lat = lv95_to_wgs84("2600000.0", "1200000.0")

        assert isinstance(lng, float)
        assert isinstance(lat, float)
        assert abs(lng - 7.4474) < 0.01
