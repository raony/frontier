"""What a traveller remembers of the ways between areas."""

from __future__ import annotations

import heapq
from collections.abc import Callable

ROUTES = "known_routes"
WATER = "known_water"
MEMORY = "geography"


def known_routes(traveller) -> dict[int, list[int]]:
    return dict(traveller.attributes.get(ROUTES, default={}, category=MEMORY))


def remember_route(traveller, origin, destination) -> None:
    """Remember having walked from `origin` to `destination` (and so the way back)."""
    if not getattr(traveller, "has_account", False) and not hasattr(traveller, "tiredness"):
        return
    routes = known_routes(traveller)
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
    return dict(traveller.attributes.get(WATER, default={}, category=MEMORY))


def remember_water(traveller, source) -> None:
    known = known_water(traveller)
    if source.location is not None and known.get(source.location.id) != source.id:
        known[source.location.id] = source.id
        traveller.attributes.add(WATER, known, category=MEMORY)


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
