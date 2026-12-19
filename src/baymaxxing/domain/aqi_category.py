"""S2-05: US AQI category mapping and display colours (FR-03).

Single source of truth for category names: AQIService and the
dashboard both use category_for(); the GUI only adds colours.
"""
from __future__ import annotations

# (upper AQI limit, category name) - US AQI bands.
CATEGORY_LIMITS = (
    (50, "Good"),
    (100, "Moderate"),
    (150, "Unhealthy for Sensitive Groups"),
    (200, "Unhealthy"),
    (300, "Very Unhealthy"),
)

# Standard US AQI colours, with a readable text colour for each.
CATEGORY_COLOURS = {
    "Good": ("#00e400", "#1f2933"),
    "Moderate": ("#ffff00", "#1f2933"),
    "Unhealthy for Sensitive Groups": ("#ff7e00", "#1f2933"),
    "Unhealthy": ("#ff0000", "#ffffff"),
    "Very Unhealthy": ("#8f3f97", "#ffffff"),
    "Hazardous": ("#7e0023", "#ffffff"),
}


def category_for(aqi: int) -> str:
    if isinstance(aqi, bool) or not isinstance(aqi, (int, float)) \
            or aqi != aqi or aqi < 0:
        raise ValueError("AQI must be a non-negative number")
    for limit, name in CATEGORY_LIMITS:
        if aqi <= limit:
            return name
    return "Hazardous"


def colours_for_category(category: str | None) -> tuple[str, str]:
    """(background, text) colours for a category; neutral if unknown."""
    return CATEGORY_COLOURS.get(category or "", ("#e8edf0", "#1f2933"))
