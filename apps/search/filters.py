"""Shared filter parsing utilities for search requests.

This module consolidates filter parsing logic used by both the frontend views
and the API endpoints to avoid code duplication.
"""

from typing import Any


def parse_int_filter(value: str | None) -> int | None:
    """Parse an integer filter value, returning None if invalid.

    Args:
        value: String value to parse, or None.

    Returns:
        Parsed integer or None if invalid/empty.
    """
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def parse_request_filters(request) -> dict[str, Any]:
    """Parse filter parameters from HTTP request.

    Supports both frontend parameter names (filter-canton, filter-status, etc.)
    and API parameter names (canton, status_code, etc.).

    Args:
        request: Django HTTP request object.

    Returns:
        Dict of validated filter values ready for SearchService.
    """
    filters: dict[str, Any] = {}

    # Canton filter (frontend: filter-canton, API: canton)
    if canton := request.GET.get("filter-canton") or request.GET.get("canton"):
        filters["canton"] = canton

    # Status filter (frontend: filter-status, API: status_code)
    if status := parse_int_filter(
        request.GET.get("filter-status") or request.GET.get("status_code")
    ):
        filters["status_code"] = status

    # Construction year range
    if year_min := parse_int_filter(
        request.GET.get("filter-year-min") or request.GET.get("construction_year_min")
    ):
        filters["construction_year_min"] = year_min

    if year_max := parse_int_filter(
        request.GET.get("filter-year-max") or request.GET.get("construction_year_max")
    ):
        filters["construction_year_max"] = year_max

    # Category filter (frontend: filter-category, API: category_code)
    if category := parse_int_filter(
        request.GET.get("filter-category") or request.GET.get("category_code")
    ):
        filters["category_code"] = category

    # Municipality ID (API only typically)
    if municipality_id := parse_int_filter(request.GET.get("municipality_id")):
        filters["municipality_id"] = municipality_id

    # Heating system (API only typically)
    if heating := parse_int_filter(request.GET.get("heating_system_1_code")):
        filters["heating_system_1_code"] = heating

    return filters


def get_sort_param(request) -> list[str] | None:
    """Extract sort parameter from request.

    Args:
        request: Django HTTP request object.

    Returns:
        List with single sort expression, or None if no sort specified.
    """
    sort_by = request.GET.get("sort-by") or request.GET.get("sort")
    if sort_by and sort_by != "egid":
        return [sort_by]
    return None
