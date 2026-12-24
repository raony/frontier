"""Noticing the land: the feature of a region, and places one comes upon on the way.

Someone untrained in the `wilderness` may walk right past the lone oak that marks a region,
and then can't tell the area from any other; they may notice it another time, or by
searching. On the way through unknown land, a cave or a hollow never seen before makes a
traveller stop (`come_upon_place`).
"""

from __future__ import annotations

import random

from world.actions.seek import skill_value

from . import proximity
from .lattice import region_center, region_of
from .memory import MEMORY, SKILL, known_routes

NOTICED = "noticed_features"
PLACES = "places_come_upon"
UNTRAINED = 0.65


def _ids(viewer, key: str) -> list[int] | None:
    found = viewer.attributes.get(key, category=MEMORY)
    return list(found) if found is not None else None


def has_noticed(viewer, area) -> bool:
    """Whether `viewer` knows `area` by its feature. Those who keep no track of what they
    see, and whoever walked there before anyone kept count, do."""
    if not area.feature or not proximity.tracks_sight(viewer) or getattr(viewer, "is_superuser", False):
        return True
    noticed = _ids(viewer, NOTICED)
    return area.id in known_routes(viewer) if noticed is None else area.id in noticed


def notice(viewer, area) -> None:
    noticed = _ids(viewer, NOTICED)
    if noticed is None:
        noticed = list(known_routes(viewer))
    if area.id not in noticed:
        noticed.append(area.id)
    viewer.attributes.add(NOTICED, noticed, category=MEMORY)


def notice_chance(viewer) -> float:
    trained = min(1.0, skill_value(viewer, SKILL))
    return (UNTRAINED + (1 - UNTRAINED) * trained) * getattr(viewer, "perception", 1.0)


def look_for_feature(viewer, area) -> bool:
    """On coming into `area`: `viewer` may notice what marks it."""
    if not area.feature or not proximity.tracks_sight(viewer):
        return False
    if _ids(viewer, NOTICED) is None:
        viewer.attributes.add(NOTICED, list(known_routes(viewer)), category=MEMORY)
    if has_noticed(viewer, area) or not proximity.can_look(viewer) or random.random() >= notice_chance(viewer):
        return False
    notice(viewer, area)
    return True


def makes_out(viewer, cell) -> bool:
    """Whether `viewer` can tell the feature at `cell` from a mile off."""
    from .places import area_at

    if cell != region_center(region_of(cell)):
        return False
    area = area_at(cell)
    return skill_value(viewer, SKILL) >= 1 or getattr(viewer, "is_superuser", False) or (
        area is not None and has_noticed(viewer, area)
    )


def come_upon_place(viewer, area) -> str | None:
    """The first smaller place in `area` that `viewer` has never come upon, now noted."""
    from .places import LocalPlace

    if not proximity.can_look(viewer):
        return None
    seen = _ids(viewer, PLACES) or []
    new = [way.destination for way in area.exits if isinstance(way.destination, LocalPlace) and way.destination.id not in seen]
    if not new:
        return None
    viewer.attributes.add(PLACES, [*seen, *(place.id for place in new)], category=MEMORY)
    name = new[0].key
    return name[0].lower() + name[1:]
