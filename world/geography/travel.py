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

from django.conf import settings
from evennia import AttributeProperty, DefaultScript, search_object

from .lattice import ABBREVIATIONS, COMPASS, Hex, bearing, cell_position, next_cell_along, region_center, region_position
from .memory import known_routes
from .places import Area, connect, ensure_area, way_to
from .worldmap import cell_biome, region_biome

WALKING_MINUTES = 20
RIDING_FACTOR = 0.75
KNOWN_WAY_FACTOR = 0.8
TIME_SCALE = 1.0
SEARCH_RADIUS = 4


class Blocked(Exception):
    """The journey can't go on; the message says why."""


def leg_seconds(traveller, destination, known: bool) -> float:
    minutes = WALKING_MINUTES * destination.biome.pace
    body = getattr(traveller, "body", None)
    if body is not None:
        minutes *= body.movement_factor
    if getattr(traveller, "mount", None):
        minutes *= RIDING_FACTOR
    if known:
        minutes *= KNOWN_WAY_FACTOR
    return max(1.0, minutes * 60 / settings.TIME_FACTOR * TIME_SCALE)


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
    """The plan of a journey, kept in the travel script's attributes."""

    def __init__(self, script):
        self.script = script

    @property
    def traveller(self):
        return self.script.obj

    def next_area(self, current: Area) -> Area:
        mode = self.script.mode
        if mode == "path":
            remaining = self.script.path
            if not remaining:
                raise Blocked("You have arrived.")
            found = search_object(f"#{remaining[0]}")
            if not found or not way_to(current, found[0]):
                raise Blocked("You lose the way you remembered.")
            return found[0]

        if mode == "biome":
            target = Hex.from_key(self.script.target_region)
            heading = bearing(cell_position(current.cell), region_position(target))
            cell = next_cell_along(current.cell, current.cell, heading)
        else:
            cell = next_cell_along(Hex.from_key(self.script.start_cell), current.cell, self.script.heading)
        area = ensure_area(cell)
        if area is None:
            biome = cell_biome(cell)
            if biome is not None and not biome.passable:
                raise Blocked(f"{biome.plural.capitalize()} blocks your way.")
            raise Blocked("You find no way further in that direction.")
        return area

    def arrived(self, area: Area) -> str | None:
        """A message if the journey ends in `area`."""
        mode = self.script.mode
        if mode == "path":
            return None if self.script.path else f"You arrive at {area.key}."
        if mode == "biome":
            if area.biome_key == self.script.target_biome:
                return f"You have reached {area.biome.plural}."
            return None
        if area.biome_key != self.script.start_biome:
            return f"The land changes: you have reached {area.biome.plural}."
        return None


class TravelScript(DefaultScript):
    """Moves its object along a journey, one area per repeat."""

    mode = AttributeProperty(default="heading")
    heading = AttributeProperty(default=0.0)
    direction = AttributeProperty(default="")
    start_cell = AttributeProperty(default=None)
    start_biome = AttributeProperty(default=None)
    target_biome = AttributeProperty(default=None)
    target_region = AttributeProperty(default=None)
    path = AttributeProperty(default=list)
    next_id = AttributeProperty(default=None)
    here_id = AttributeProperty(default=None)

    def at_script_creation(self):
        self.key = "travel"
        self.persistent = True
        self.start_delay = True
        self.repeats = 0

    def plan_leg(self):
        """Pick the next area and wait the time it takes to get there. Raises Blocked."""
        traveller = self.obj
        current = traveller.location
        area = Journey(self).next_area(current)
        known = area.id in known_routes(traveller).get(current.id, [])
        self.next_id = area.id
        self.here_id = current.id
        self.stop()
        self.start(interval=max(1, round(leg_seconds(traveller, area, known))), start_delay=True, repeats=0)
        return area

    def at_repeat(self):
        traveller = self.obj
        current = traveller.location
        if current is None or current.id != self.here_id or getattr(traveller, "is_dead", False):
            return self.delete()
        if getattr(traveller, "is_resting", False) or getattr(traveller, "is_unconscious", False):
            traveller.msg("You stop travelling.")
            return self.delete()
        found = search_object(f"#{self.next_id}")
        if not found:
            return self.delete()
        area = found[0]
        exit_obj = connect(current, area)
        exit_obj.at_traverse(traveller, area)
        if traveller.location != area:
            traveller.msg("You can't go on.")
            return self.delete()
        if self.mode == "path":
            self.path = list(self.path)[1:]
        message = Journey(self).arrived(area)
        if message:
            traveller.msg(message)
            return self.delete()
        try:
            self.plan_leg()
        except Blocked as blocked:
            traveller.msg(str(blocked))
            self.delete()


def current_journey(traveller):
    found = traveller.scripts.get("travel")
    return found[0] if found else None


def stop_journey(traveller) -> bool:
    journey = current_journey(traveller)
    if journey:
        journey.delete()
        return True
    return False


def begin(traveller, **plan):
    """Start a journey from the traveller's area. Returns the first destination or raises Blocked."""
    stop_journey(traveller)
    script = traveller.scripts.add(TravelScript, autostart=False)
    for name, value in plan.items():
        setattr(script, name, value)
    try:
        return script.plan_leg()
    except Blocked:
        script.delete()
        raise


def parse_direction(word: str) -> str | None:
    word = ABBREVIATIONS.get(word, word)
    return word if word in COMPASS else None
