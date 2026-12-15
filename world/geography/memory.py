"""What a traveller remembers of the ways between areas."""

from __future__ import annotations

from collections import deque

ROUTES = "known_routes"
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


def known_path(traveller, origin, destination) -> list[int] | None:
    """Ids of the areas to walk through, from origin (excluded) to destination, along
    remembered ways only. None if the traveller doesn't know a way."""
    routes = known_routes(traveller)
    previous = {origin.id: None}
    queue = deque([origin.id])
    while queue:
        current = queue.popleft()
        if current == destination.id:
            path = []
            while current != origin.id:
                path.append(current)
                current = previous[current]
            return path[::-1]
        for neighbour in routes.get(current, []):
            if neighbour not in previous:
                previous[neighbour] = current
                queue.append(neighbour)
    return None
