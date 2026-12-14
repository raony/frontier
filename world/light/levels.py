"""How much light there is in a place."""


def emitted(obj) -> int:
    light = getattr(obj, "light", None)
    return getattr(light, "level", 0) if light is not None else 0


def light_level(location) -> int:
    """Ambient light (the sun outdoors) or the brightest flame around.

    Flames count when they lie in the room or are held or worn by someone
    in it; anything packed inside a container does not shine.
    """
    if location is None:
        return 0
    levels = [emitted(location)]
    for obj in location.contents:
        levels.append(emitted(obj))
        if hasattr(obj, "held_items"):
            levels.extend(emitted(carried) for carried in obj.contents)
    return max(levels)
