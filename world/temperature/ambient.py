"""Air temperature, in degrees Celsius: what a place's own air is, plus the fires in it.

Out in the land the air follows the climate (`world.climate`); hand-built rooms keep the
temperature builders give them.
"""

from __future__ import annotations

from world.climate.outdoors import sun_warmth
from world.geography import proximity

DEFAULT_TEMPERATURE = 20.0

AIR_WORDS = (
    (-10, "bitterly cold"),
    (0, "freezing"),
    (8, "cold"),
    (15, "cool"),
    (23, "mild"),
    (29, "warm"),
    (36, "hot"),
    (float("inf"), "scorching"),
)


def heat_from_sources(location, creature=None) -> float:
    """Degrees added by the fires burning in the place, or only by those `creature` is by. Walls
    hold it in (`holds_heat`)."""
    total = 0.0
    for obj in location.contents:
        heat = getattr(obj, "heat", 0) or 0
        light = getattr(obj, "light", None)
        if heat and light is not None and light.is_lit and (creature is None or proximity.together(creature, obj)):
            total += heat
    return total * getattr(location, "holds_heat", 1.0)


def base_temperature(location) -> float:
    """The air of a place without its fires; of whatever it lies in if it has none itself."""
    while location is not None:
        air = getattr(location, "air", None)
        if air is not None:
            return air
        location = location.location
    return DEFAULT_TEMPERATURE


def ambient_temperature(location) -> float:
    """The air by the fires of a place, if it has any."""
    if location is None:
        return DEFAULT_TEMPERATURE
    return base_temperature(location) + heat_from_sources(location)


def air_around(creature, location=None) -> float:
    """The air where `creature` is, warmed by the fires it is close to. For someone looking
    from elsewhere, the air of `location` alone."""
    location = location or getattr(creature, "location", None)
    if location is None:
        return DEFAULT_TEMPERATURE
    if getattr(creature, "location", None) != location:
        return base_temperature(location)
    return base_temperature(location) + heat_from_sources(location, creature)


def felt_temperature(creature) -> float:
    """The air as it feels on `creature`: the sun adds to it."""
    return air_around(creature) + sun_warmth(getattr(creature, "location", None))


def describe_air(celsius: float) -> str:
    return next(word for limit, word in AIR_WORDS if celsius < limit)
