"""Air temperature of a place, in degrees Celsius.

For now every place has a static temperature set by builders (no climate,
seasons or day/night yet); lit heat sources such as campfires add to it.
"""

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


def heat_from_sources(location) -> float:
    """Degrees added by burning fires in the place."""
    total = 0.0
    for obj in location.contents:
        heat = getattr(obj, "heat", 0) or 0
        light = getattr(obj, "light", None)
        if heat and light is not None and light.is_lit:
            total += heat
    return total


def ambient_temperature(location) -> float:
    if location is None:
        return DEFAULT_TEMPERATURE
    base = getattr(location, "temperature", None)
    if base is None:
        base = ambient_temperature(location.location) if getattr(location, "location", None) else DEFAULT_TEMPERATURE
    return base + heat_from_sources(location)


def describe_air(celsius: float) -> str:
    return next(word for limit, word in AIR_WORDS if celsius < limit)
