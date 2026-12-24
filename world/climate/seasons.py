"""The seasons: a year of twelve months that begins with spring.

Spring is months 1 to 3, then summer, autumn and winter. The days are longest as summer
begins and shortest as winter does (`gameclock.daylight_shift`); the warmth follows a
month behind (`warmth`).
"""

from __future__ import annotations

import math

from world import gameclock

SPRING, SUMMER, AUTUMN, WINTER = "spring", "summer", "autumn", "winter"
SEASONS = (SPRING, SUMMER, AUTUMN, WINTER)
MONTHS_PER_SEASON = 3
WARMEST_AT = 4 / 12


def season(at: gameclock.GameDateTime | None = None) -> str:
    at = at or gameclock.now()
    return SEASONS[(at.month - 1) // MONTHS_PER_SEASON % len(SEASONS)]


def warmth(at: gameclock.GameDateTime | None = None) -> float:
    """How warm the time of the year is: 1 a month into summer, -1 a month into winter."""
    return math.cos(2 * math.pi * (gameclock.year_share(at) - WARMEST_AT))


def describe_season(at: gameclock.GameDateTime | None = None) -> str:
    """'early spring', 'midsummer', 'late autumn'."""
    at = at or gameclock.now()
    name = season(at)
    part = (at.month - 1) % MONTHS_PER_SEASON
    if part == 1:
        return f"mid{name}" if name in (SUMMER, WINTER) else f"mid-{name}"
    return f"{'early' if part == 0 else 'late'} {name}"
