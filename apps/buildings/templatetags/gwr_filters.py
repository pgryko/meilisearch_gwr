"""
Template filters for GWR code lookups.

These provide human-readable names for the numeric codes used in the GWR data.
"""

from django import template

register = template.Library()

# GWR Building Status Codes (GSTAT)
# Reference: https://www.housing-stat.ch/de/help/42.html
BUILDING_STATUS = {
    1001: "Projected",
    1002: "Approved",
    1003: "Under construction",
    1004: "Existing",
    1005: "Not usable",
    1007: "Demolished",
    1008: "Not realized",
}

# GWR Building Category Codes (GKAT)
BUILDING_CATEGORY = {
    1010: "Provisional",
    1020: "Single dwelling",
    1030: "Multi dwelling",
    1040: "Partial residential",
    1060: "Non-residential",
    1080: "Special",
}

# GWR Dwelling Status Codes (WSTAT)
DWELLING_STATUS = {
    3001: "Existing",
    3002: "Under construction",
    3003: "Not usable",
    3004: "Demolished",
    3005: "Not realized",
    3007: "Unknown",
}

# GWR Heating System Codes (GHEIZ)
HEATING_SYSTEM = {
    7400: "No heating",
    7410: "Single room heating",
    7420: "Floor/building heating",
    7421: "Combined heating",
    7430: "Central heating for building",
    7431: "Central heating for multiple buildings",
    7432: "Heat pump",
    7433: "Thermal solar collector",
    7434: "District heating (remote)",
    7435: "District heating (local)",
    7436: "Central heating with heat distribution",
    7440: "Electric heating",
    7450: "Other heating",
    7499: "Unknown heating",
}

# GWR Energy Source Codes (GENHZ)
ENERGY_SOURCE = {
    7500: "No energy source",
    7501: "Air",
    7510: "Heating oil",
    7511: "Heating oil (extra light)",
    7512: "Heating oil (light)",
    7513: "Heating oil (medium/heavy)",
    7520: "Natural gas",
    7530: "Electricity",
    7540: "Wood",
    7541: "Wood (logs)",
    7542: "Wood (chips)",
    7543: "Wood (pellets)",
    7550: "Heat pump",
    7560: "Solar (thermal)",
    7570: "District heating (remote)",
    7580: "Other energy source",
    7598: "Unknown energy source",
    7599: "Other",
}

# GWR Hot Water System Codes (GWWV)
HOT_WATER_SYSTEM = {
    7600: "No hot water",
    7610: "Central water heater for building",
    7620: "Central water heater for multiple buildings",
    7630: "Boiler (electric)",
    7631: "Boiler (gas)",
    7632: "Boiler (oil)",
    7633: "Heat pump",
    7634: "Combined with heating",
    7640: "District heating",
    7650: "Solar thermal",
    7660: "Other hot water",
    7699: "Unknown hot water",
}

# GWR Floor Codes (WGESCHOSSST)
FLOOR_CODE = {
    3100: "Basement (2nd level)",
    3101: "Basement (1st level)",
    3102: "Ground floor",
    3103: "Upper ground floor",
    3104: "1st floor",
    3105: "2nd floor",
    3106: "3rd floor",
    3107: "4th floor",
    3108: "5th floor",
    3109: "6th floor or higher",
    3110: "Multi-floor",
}


@register.filter
def building_status_name(code):
    """Convert building status code to human-readable name."""
    if code is None:
        return "Unknown"
    return BUILDING_STATUS.get(code, f"Code {code}")


@register.filter
def building_category_name(code):
    """Convert building category code to human-readable name."""
    if code is None:
        return "Unknown"
    return BUILDING_CATEGORY.get(code, f"Code {code}")


@register.filter
def dwelling_status_name(code):
    """Convert dwelling status code to human-readable name."""
    if code is None:
        return "Unknown"
    return DWELLING_STATUS.get(code, f"Code {code}")


@register.filter
def heating_system_name(code):
    """Convert heating system code to human-readable name."""
    if code is None:
        return "Unknown"
    return HEATING_SYSTEM.get(code, f"Code {code}")


@register.filter
def energy_source_name(code):
    """Convert energy source code to human-readable name."""
    if code is None:
        return "Unknown"
    return ENERGY_SOURCE.get(code, f"Code {code}")


@register.filter
def hot_water_system_name(code):
    """Convert hot water system code to human-readable name."""
    if code is None:
        return "Unknown"
    return HOT_WATER_SYSTEM.get(code, f"Code {code}")


@register.filter
def floor_name(code):
    """Convert floor code to human-readable name."""
    if code is None:
        return "-"
    return FLOOR_CODE.get(code, f"Floor {code}")
