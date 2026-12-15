"""Journeys: travelling across the land, area by area, in game time.

A journey moves its traveller one area (about a mile) per leg through the
same exits anyone could walk, so effort, followers, mounts and body heat all
work as usual. Each leg takes game time: WALKING_MINUTES per mile, slowed by
the land (`Biome.pace`) and the traveller's gait, quicker on a horse or along
a way the traveller already knows.

Three kinds of journey:
- heading: keep a compass bearing until the land changes (plains to mountains);
- toward a biome: make for the nearest region of that kind;
- along a remembered path to a known place.
"""

from __future__ import annotations

from evennia import AttributeProperty, search_object

from world.actions import Action, ActionFailed

from .lattice import ABBREVIATIONS, COMPASS, Hex, bearing, cell_position, next_cell_along, region_center, region_position
from .memory import known_routes
from .places import Area, connect, ensure_area, way_to
from .worldmap import cell_biome, region_biome

WALKING_MINUTES = 20
RIDING_FACTOR = 0.75
KNOWN_WAY_FACTOR = 0.8
SEARCH_RADIUS = 4


class Blocked(ActionFailed):
    """The journey can't go on; the message says why."""


def leg_seconds(traveller, destination, known: bool) -> float:
    """Game seconds to walk (or ride) into `destination`."""
    minutes = WALKING_MINUTES * destination.biome.pace
    body = getattr(traveller, "body", None)
    if body is not None:
        minutes *= body.movement_factor
    if getattr(traveller, "mount", None):
        minutes *= RIDING_FACTOR
    if known:
        minutes *= KNOWN_WAY_FACTOR
    return minutes * 60


def nearest_region_of(biome, around: Hex) -> Hex | None:
    """The closest region of `biome` within SEARCH_RADIUS regions of `around`."""
    here = cell_position(region_center(around))
    best = None
    for q in range(-SEARCH_RADIUS, SEARCH_RADIUS + 1):
        for r in range(-SEARCH_RADIUS, SEARCH_RADIUS + 1):
            region = Hex(around.q + q, around.r + r)
            if region.distance(around) > SEARCH_RADIUS:
                continue
            found = region_biome(region)
            if found is None or found.key != biome.key:
                continue
            x, y = region_position(region)
            distance = (x - here[0]) ** 2 + (y - here[1]) ** 2
            if best is None or distance < best[0]:
                best = (distance, region)
    return best[1] if best else None


class Journey:
    """The plan of a journey, kept in the Travel action's attributes."""

    def __init__(self, travel):
        self.travel = travel

    @property
    def traveller(self):
        return self.travel.actor

    def next_area(self, current: Area) -> Area:
        mode = self.travel.mode
        if mode == "path":
            remaining = self.travel.path
            if not remaining:
                raise Blocked("You have arrived.")
            found = search_object(f"#{remaining[0]}")
            if not found or not way_to(current, found[0]):
                raise Blocked("You lose the way you remembered.")
            return found[0]

        if mode == "biome":
            target = Hex.from_key(self.travel.target_region)
            heading = bearing(cell_position(current.cell), region_position(target))
            cell = next_cell_along(current.cell, current.cell, heading)
        else:
            cell = next_cell_along(Hex.from_key(self.travel.start_cell), current.cell, self.travel.heading)
        area = ensure_area(cell)
        if area is None:
            biome = cell_biome(cell)
            if biome is not None and not biome.passable:
                raise Blocked(f"{biome.plural.capitalize()} blocks your way.")
            raise Blocked("You find no way further in that direction.")
        return area

    def arrived(self, area: Area) -> str | None:
        """A message if the journey ends in `area`."""
        mode = self.travel.mode
        if mode == "path":
            return None if self.travel.path else f"You arrive at {area.key}."
        if mode == "biome":
            if area.biome_key == self.travel.target_biome:
                return f"You have reached {area.biome.plural}."
            return None
        if area.biome_key != self.travel.start_biome:
            return f"The land changes: you have reached {area.biome.plural}."
        return None


class Travel(Action):
    """A journey: one area (about a mile) per step."""

    noun = "travelling"
    mode = AttributeProperty(default="heading")
    heading = AttributeProperty(default=0.0)
    direction = AttributeProperty(default="")
    start_cell = AttributeProperty(default=None)
    start_biome = AttributeProperty(default=None)
    target_biome = AttributeProperty(default=None)
    target_region = AttributeProperty(default=None)
    path = AttributeProperty(default=list)
    next_id = AttributeProperty(default=None)

    def plan_leg(self) -> float:
        """Pick the next area; return the game seconds it takes to get there. Raises Blocked."""
        traveller = self.actor
        current = traveller.location
        area = Journey(self).next_area(current)
        self.next_id = area.id
        known = area.id in known_routes(traveller).get(current.id, [])
        return leg_seconds(traveller, area, known)

    def at_begin(self) -> float:
        if not isinstance(self.actor.location, Area):
            raise Blocked("You need to be out in the open to travel.")
        return self.plan_leg()

    def at_step(self) -> float | None:
        traveller = self.actor
        found = search_object(f"#{self.next_id}")
        if not found:
            raise Blocked("You lose your way.")
        area = found[0]
        self.traverse(connect(traveller.location, area), area)
        if traveller.location != area:
            raise Blocked("You can't go on.")
        if self.mode == "path":
            self.path = list(self.path)[1:]
        message = Journey(self).arrived(area)
        if message:
            traveller.msg(message)
            return None
        return self.plan_leg()


def current_journey(traveller) -> Travel | None:
    action = traveller.actions.current
    return action if isinstance(action, Travel) else None


def begin(traveller, **plan) -> Travel:
    """Set off from the traveller's area. Raises Blocked."""
    return traveller.actions.start(Travel, **plan)


def parse_direction(word: str) -> str | None:
    word = ABBREVIATIONS.get(word, word)
    return word if word in COMPASS else None
