"""What a traveller remembers of the land: ways walked, fresh water, marks, things left lying.

Memories fade. Each lasts as many game days as the `wilderness` skill and a keen eye
allow (`LASTING_DAYS` x perception), longer the more often it was renewed and for what is
worth remembering (`WATER_MATTERS`, `MARKS_MATTER`); a master forgets nothing. Seeing the
thing again, or walking the way again, renews it. A memory with no record of when it
was formed holds for good.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable

from evennia.utils.dbserialize import deserialize

from world import gameclock

ROUTES = "known_routes"
WATER = "known_water"
MEMORY = "geography"
RENEWED = "memories"
SKILL = "wilderness"
LASTING_DAYS = (10, 30, 120)
MOST_RENEWALS = 10
WATER_MATTERS = 3.0
MARKS_MATTER = 3.0
DAY = 86400
SAME_VISIT = 3600
NEW_LEG_HOURS = 0.5
KNOWN_LEG_HOURS = 0.1


def lasting_days(traveller) -> float:
    """How long a thing seen once stays in mind."""
    skill = traveller.get_skill_value(SKILL) if hasattr(traveller, "get_skill_value") else 0.0
    if skill >= len(LASTING_DAYS):
        return math.inf
    low = int(skill)
    days = LASTING_DAYS[low]
    if low + 1 < len(LASTING_DAYS):
        days += (LASTING_DAYS[low + 1] - days) * (skill - low)
    return days * getattr(traveller, "perception", 1.0)


def renewed(traveller) -> dict[str, tuple[float, int]]:
    """When each memory was last renewed, and how many times."""
    if not hasattr(traveller, "attributes"):
        return {}
    return deserialize(traveller.attributes.get(RENEWED, default={}, category=MEMORY))


def renew(traveller, *keys: str) -> None:
    found, now = renewed(traveller), gameclock.now_seconds()
    for key in keys:
        last, times = found.get(key, (None, 0))
        if last is None or not 0 <= now - last < SAME_VISIT:
            times += 1
        found[key] = (now, min(MOST_RENEWALS, times))
    traveller.attributes.add(RENEWED, found, category=MEMORY)


def drop_memory(traveller, *keys: str) -> None:
    found = renewed(traveller)
    if any(key in found for key in keys):
        for key in keys:
            found.pop(key, None)
        traveller.attributes.add(RENEWED, found, category=MEMORY)


def recaller(traveller, matters: float = 1.0) -> Callable[[str], bool]:
    """A test for whether `traveller` still has the memory of a key in mind."""
    found, now, days = renewed(traveller), gameclock.now_seconds(), lasting_days(traveller) * matters

    def recalls(key: str) -> bool:
        if key not in found:
            return True
        last, times = found[key]
        return now - last <= days * times * DAY

    return recalls


def route_key(a: int, b: int) -> str:
    return f"way:{min(a, b)}:{max(a, b)}"


def known_routes(traveller) -> dict[int, list[int]]:
    """The ways between areas the traveller still remembers: area id -> neighbours' ids."""
    recalls = recaller(traveller)
    routes = {}
    for a, neighbours in deserialize(traveller.attributes.get(ROUTES, default={}, category=MEMORY)).items():
        kept = [b for b in neighbours if recalls(route_key(a, b))]
        if kept:
            routes[a] = kept
    return routes


def remember_route(traveller, origin, destination) -> None:
    """Remember having walked from `origin` to `destination` (and so the way back)."""
    if not getattr(traveller, "has_account", False) and not hasattr(traveller, "tiredness"):
        return
    routes = known_routes(traveller)
    known = destination.id in routes.get(origin.id, [])
    if hasattr(traveller, "practise"):
        traveller.practise(SKILL, KNOWN_LEG_HOURS if known else NEW_LEG_HOURS)
    if not known:
        drop_memory(traveller, route_key(origin.id, destination.id))
    renew(traveller, route_key(origin.id, destination.id))
    for a, b in ((origin.id, destination.id), (destination.id, origin.id)):
        neighbours = list(routes.get(a, []))
        if b not in neighbours:
            neighbours.append(b)
        routes[a] = neighbours
    traveller.attributes.add(ROUTES, routes, category=MEMORY)


def knows(traveller, area) -> bool:
    return area.id in known_routes(traveller)


def known_path(traveller, origin, destination, cost: Callable[[int, int], float] | None = None) -> list[int] | None:
    """Ids of the areas to walk through, from origin (excluded) to destination, along
    remembered ways only: the cheapest by `cost(from_id, to_id)` (by default the fewest
    legs). None if the traveller doesn't know a way."""
    routes = known_routes(traveller)
    cost = cost or (lambda a, b: 1.0)
    best = {origin.id: 0.0}
    previous = {origin.id: None}
    queue = [(0.0, origin.id)]
    while queue:
        spent, current = heapq.heappop(queue)
        if current == destination.id:
            path = []
            while current != origin.id:
                path.append(current)
                current = previous[current]
            return path[::-1]
        if spent > best.get(current, float("inf")):
            continue
        for neighbour in routes.get(current, []):
            total = spent + cost(current, neighbour)
            if total < best.get(neighbour, float("inf")):
                best[neighbour] = total
                previous[neighbour] = current
                heapq.heappush(queue, (total, neighbour))
    return None


def leg_minutes(from_id: int, to_id: int) -> float:
    """Minutes at a walk from one area to its neighbour, by the exit between them."""
    from evennia import search_object

    from .biomes import WALKING_MINUTES
    from .places import way_to

    origin = search_object(f"#{from_id}")
    destination = search_object(f"#{to_id}")
    exit_obj = way_to(origin[0], destination[0]) if origin and destination else None
    return getattr(exit_obj, "travel_minutes", None) or WALKING_MINUTES


def known_water(traveller) -> dict[int, int]:
    """Fresh water the traveller has come across: area id -> id of the source."""
    recalls = recaller(traveller, WATER_MATTERS)
    known = deserialize(traveller.attributes.get(WATER, default={}, category=MEMORY))
    return {area_id: source_id for area_id, source_id in known.items() if recalls(f"water:{area_id}")}


def remember_water(traveller, source) -> None:
    known = known_water(traveller)
    if source.location is None:
        return
    area_id = source.location.id
    if known.get(area_id) != source.id:
        drop_memory(traveller, f"water:{area_id}")
        known[area_id] = source.id
        traveller.attributes.add(WATER, known, category=MEMORY)
    renew(traveller, f"water:{area_id}")


def nearest_water(traveller) -> tuple[object, list[int], float] | None:
    """The quickest known way to fresh water: (source, path of area ids, minutes)."""
    from evennia import search_object

    here = traveller.location
    best = None
    for area_id, source_id in known_water(traveller).items():
        found = search_object(f"#{source_id}")
        area = search_object(f"#{area_id}")
        if not found or not area or found[0].location != area[0]:
            continue
        path = [] if area[0] == here else known_path(traveller, here, area[0], cost=leg_minutes)
        if path is None:
            continue
        stops = [here.id, *path]
        minutes = sum(leg_minutes(a, b) for a, b in zip(stops, stops[1:]))
        if best is None or minutes < best[2]:
            best = (found[0], path, minutes)
    return best
