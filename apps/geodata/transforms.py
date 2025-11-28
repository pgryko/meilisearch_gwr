"""
Coordinate transformation utilities for Swiss LV95 and WGS84.

LV95 (EPSG:2056): Swiss national coordinate system
WGS84 (EPSG:4326): World Geodetic System (used by GPS, web maps)

This module provides bidirectional transformation between these systems
using pyproj for accurate geodetic calculations.
"""

from functools import lru_cache
from typing import Union

from pyproj import CRS, Transformer

# Swiss LV95 coordinate system (EPSG:2056)
LV95 = CRS.from_epsg(2056)

# WGS84 coordinate system (EPSG:4326)
WGS84 = CRS.from_epsg(4326)

# Create transformers (thread-safe, cached)
_transformer_to_wgs84 = Transformer.from_crs(LV95, WGS84, always_xy=True)
_transformer_to_lv95 = Transformer.from_crs(WGS84, LV95, always_xy=True)

# Swiss coordinate bounds (approximate)
LV95_EAST_MIN = 2485000.0
LV95_EAST_MAX = 2833500.0
LV95_NORTH_MIN = 1074000.0
LV95_NORTH_MAX = 1296000.0

# Swiss WGS84 bounds (approximate)
WGS84_LNG_MIN = 5.9
WGS84_LNG_MAX = 10.6
WGS84_LAT_MIN = 45.8
WGS84_LAT_MAX = 47.9


def _to_float(value: Union[str, float, int]) -> float:
    """Convert value to float, handling string inputs from SQLite."""
    if value is None:
        raise ValueError("Coordinate value cannot be None")
    return float(value)


def lv95_to_wgs84(
    east: Union[str, float, int],
    north: Union[str, float, int],
) -> tuple[float, float]:
    """
    Convert Swiss LV95 coordinates to WGS84.

    Args:
        east: LV95 East coordinate (Easting, ~2.4M-2.8M)
        north: LV95 North coordinate (Northing, ~1.0M-1.3M)

    Returns:
        Tuple of (longitude, latitude) in WGS84

    Example:
        >>> lv95_to_wgs84(2600000.0, 1200000.0)
        (7.438632495085727, 46.95108228083167)  # Bern area
    """
    east_f = _to_float(east)
    north_f = _to_float(north)

    lng, lat = _transformer_to_wgs84.transform(east_f, north_f)
    return (lng, lat)


def wgs84_to_lv95(
    lng: Union[str, float, int],
    lat: Union[str, float, int],
) -> tuple[float, float]:
    """
    Convert WGS84 coordinates to Swiss LV95.

    Args:
        lng: WGS84 longitude (~5.9-10.6 for Switzerland)
        lat: WGS84 latitude (~45.8-47.9 for Switzerland)

    Returns:
        Tuple of (east, north) in LV95

    Example:
        >>> wgs84_to_lv95(7.4474, 46.9480)
        (2600766.0361..., 1199667.3254...)  # Bern area
    """
    lng_f = _to_float(lng)
    lat_f = _to_float(lat)

    east, north = _transformer_to_lv95.transform(lng_f, lat_f)
    return (east, north)


def is_valid_lv95(
    east: Union[str, float, int, None],
    north: Union[str, float, int, None],
) -> bool:
    """
    Check if coordinates are valid Swiss LV95 coordinates.

    Args:
        east: LV95 East coordinate
        north: LV95 North coordinate

    Returns:
        True if coordinates are within valid Swiss bounds
    """
    if east is None or north is None:
        return False

    try:
        east_f = float(east)
        north_f = float(north)
    except (TypeError, ValueError):
        return False

    return (
        LV95_EAST_MIN <= east_f <= LV95_EAST_MAX
        and LV95_NORTH_MIN <= north_f <= LV95_NORTH_MAX
    )


def is_valid_wgs84_switzerland(
    lng: Union[str, float, int, None],
    lat: Union[str, float, int, None],
) -> bool:
    """
    Check if WGS84 coordinates are within Switzerland.

    Args:
        lng: WGS84 longitude
        lat: WGS84 latitude

    Returns:
        True if coordinates are within Swiss bounds
    """
    if lng is None or lat is None:
        return False

    try:
        lng_f = float(lng)
        lat_f = float(lat)
    except (TypeError, ValueError):
        return False

    return (
        WGS84_LNG_MIN <= lng_f <= WGS84_LNG_MAX
        and WGS84_LAT_MIN <= lat_f <= WGS84_LAT_MAX
    )


@lru_cache(maxsize=10000)
def lv95_to_wgs84_cached(east: float, north: float) -> tuple[float, float]:
    """
    Cached version of lv95_to_wgs84 for repeated transformations.

    Use this when transforming many coordinates where duplicates are likely.
    """
    return lv95_to_wgs84(east, north)


def transform_building_coordinates(
    gkode: Union[str, float, None],
    gkodn: Union[str, float, None],
) -> tuple[float, float] | None:
    """
    Transform GWR building coordinates to WGS84.

    Handles the common case of GWR GKODE/GKODN fields which may be
    None or invalid.

    Args:
        gkode: GWR East coordinate (GKODE field)
        gkodn: GWR North coordinate (GKODN field)

    Returns:
        Tuple of (longitude, latitude) in WGS84, or None if invalid
    """
    if not is_valid_lv95(gkode, gkodn):
        return None

    try:
        return lv95_to_wgs84(gkode, gkodn)
    except (TypeError, ValueError):
        return None
