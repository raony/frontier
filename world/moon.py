"""The moon: its phase, when it is up and how much it lights the land at night.

A month is one cycle: new on the 1st, full on the 16th. A new moon rises with the sun
and every day later, so a full moon rises at dusk and is up all night. Its light is
enough to see by out in the open around full moon only; under trees less gets through.
"""

from __future__ import annotations

import math

from world import gameclock

FULL_LIGHT = 32
CYCLE_DAYS = 30
FIRST_RISE_HOUR = 6
HOURS_UP = 12
UNDER_TREES = 0.5


def phase(at: gameclock.GameDateTime | None = None) -> float:
    """0 at new moon, 0.5 at full moon, up to 1."""
    at = at or gameclock.now()
    return (at.day - 1 + at.fractional_hour / 24) / CYCLE_DAYS % 1


def illumination(at: gameclock.GameDateTime | None = None) -> float:
    """The share of its face that is lit, 0 to 1."""
    return (1 - math.cos(2 * math.pi * phase(at))) / 2


def height(at: gameclock.GameDateTime | None = None) -> float:
    """How high it stands, 0 at the horizon or below, 1 at its highest."""
    at = at or gameclock.now()
    since_rise = (at.fractional_hour - FIRST_RISE_HOUR - 24 * phase(at)) % 24
    return math.sin(math.pi * since_rise / HOURS_UP) if since_rise < HOURS_UP else 0.0


def moonlight_level(at: gameclock.GameDateTime | None = None) -> int:
    """Light on open land, on the same scale as sunlight (0 to 100)."""
    at = at or gameclock.now()
    return round(FULL_LIGHT * illumination(at) * min(1.0, 3 * height(at)))


def describe_moon(at: gameclock.GameDateTime | None = None) -> str:
    """What the moon looks like: 'a half moon', 'a full moon'."""
    lit = illumination(at)
    if lit < 0.03:
        return "a new moon"
    if lit < 0.35:
        return "a thin crescent moon"
    if lit < 0.65:
        return "a half moon"
    if lit < 0.97:
        return "a nearly full moon"
    return "a full moon"


def moon_is_seen(at: gameclock.GameDateTime | None = None) -> bool:
    return height(at) > 0 and illumination(at) >= 0.03
