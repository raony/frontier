"""Journeys: travelling across the land, area by area, in game time.

A journey is a series of walks: each leg goes through the exit into the next
area exactly as typing its direction would, so the time and effort of the leg
come from the exit (`AreaExit`) and followers, mounts and body heat all work as
usual.

Three kinds of journey:
- heading: keep a compass bearing until the land changes (plains to mountains);
- toward a biome: make for the nearest region of that kind;
- along a remembered path to a known place, or to a mark of your own (see
  `marks`), walking up to what was marked once there.

The first two stop at a smaller place never seen before (`come_upon_place`), and any of them
at a bad fall; `go_on` takes the journey up again.
"""

from __future__ import annotations

import math

from evennia import AttributeProperty, search_object
from evennia.utils.dbserialize import deserialize

from world.actions import ActionFailed, Walk
from world.utils import narrate

from .lattice import ABBREVIATIONS, COMPASS, Hex, bearing, cell_position, next_cell_along, region_center, region_position
from .biomes import get_biome
from . import proximity
from .noticing import come_upon_place
from .places import Area, connect, ensure_area, way_to
from .worldmap import cell_biome, region_biome

SEARCH_RADIUS = 4
PUT_ASIDE = "journey"


class Blocked(ActionFailed):
    """The journey can't go on; the message says why."""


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
            name = area.get_display_name(self.traveller, command_narration=True)
            return None if self.travel.path else f"You arrive at {name}."
        if mode == "biome":
            if area.biome_key == self.travel.target_biome:
                return f"You have reached {area.biome.plural}."
            return None
        if area.biome_key != self.travel.start_biome:
            return f"The land changes: you have reached {area.biome.plural}."
        return None


class Travel(Walk):
    """A journey: a walk through one area after another (about a mile each)."""

    noun = "travelling"
    mode = AttributeProperty(default="heading")
    heading = AttributeProperty(default=0.0)
    direction = AttributeProperty(default="")
    start_cell = AttributeProperty(default=None)
    start_biome = AttributeProperty(default=None)
    target_biome = AttributeProperty(default=None)
    target_region = AttributeProperty(default=None)
    target_name = AttributeProperty(default="")
    path = AttributeProperty(default=list)
    approach_id = AttributeProperty(default=None)
    approaching = AttributeProperty(default=False)
    plan_attributes = (
        "until", "mode", "heading", "direction", "start_cell", "start_biome", "target_biome", "target_region",
        "target_name", "path", "approach_id",
    )

    def progress_label(self) -> str:
        if self.mode == "heading":
            return f"Travelling {self.direction}"
        if self.mode == "biome":
            return f"Travelling toward {get_biome(self.target_biome).plural}"
        if self.approaching:
            return f"Approaching {self.target_name}"
        return f"Travelling to {self.target_name}" if self.target_name else "Travelling"

    def plan_leg(self) -> float:
        """Pick the way into the next area; return the game seconds it takes. Raises Blocked."""
        current = self.actor.location
        area = Journey(self).next_area(current)
        self.exit_id = connect(current, area).id
        return super().at_begin() * self.straightness(current, area)

    def straightness(self, current: Area, area: Area) -> float:
        """How much of the leg counts toward the heading: areas have no neighbours due east
        or west, so the zigzag of legs that way is walked as the straight line it stands for."""
        if self.mode != "heading":
            return 1.0
        leg = bearing(cell_position(current.cell), cell_position(area.cell))
        return max(0.5, math.cos(math.radians(leg - self.heading)))

    def at_begin(self) -> float:
        if not isinstance(self.actor.location, Area):
            raise Blocked("You need to be out in the open to travel.")
        return self.plan_leg()

    def at_step(self) -> float | None:
        if self.approaching:
            return self.walk_up_to_mark()
        return super().at_step()

    def at_arrival(self) -> float | None:
        area = self.actor.location
        if self.mode == "path":
            self.path = list(self.path)[1:]
        message = Journey(self).arrived(area)
        if message:
            self.actor.msg(message)
            return self.head_for_mark()
        found = come_upon_place(self.actor, area) if self.mode != "path" else None
        if found:
            self.actor.msg(f"You come upon {found} and stop to look. (`travel on` to go on your way.)")
            put_aside(self)
            return None
        return self.plan_leg()

    def at_fall(self) -> None:
        put_aside(self)

    def head_for_mark(self) -> float | None:
        """Once in the marked area, walk up to what was marked."""
        target = search_object(f"#{self.approach_id}") if self.approach_id else []
        if not target or not proximity.uses_spots(self.actor.location):
            return None
        if target[0].location != self.actor.location or proximity.together(self.actor, target[0]):
            return None
        self.approaching = True
        return proximity.APPROACH_MINUTES * 60

    def walk_up_to_mark(self) -> None:
        actor = self.actor
        found = search_object(f"#{self.approach_id}")
        if not found or found[0].location != actor.location:
            raise Blocked(f"You can't find {self.target_name} any more.")
        proximity.approach(actor, found[0])
        narrate(actor, "$You() $conj(come) up to $you(target).", target=found[0])
        return None


def current_journey(traveller) -> Travel | None:
    action = traveller.actions.current
    return action if isinstance(action, Travel) else None


def put_aside(journey: Travel) -> None:
    """Remember a journey cut short on the way, to go on with later (`go_on`)."""
    journey.actor.attributes.add(PUT_ASIDE, journey.plan(), category="geography")


def go_on(traveller) -> bool:
    """Take up the journey put aside. False if there is none."""
    plan = traveller.attributes.get(PUT_ASIDE, category="geography")
    if not plan:
        return False
    traveller.attributes.remove(PUT_ASIDE, category="geography")
    traveller.actions.resume(deserialize(plan))
    return True


def begin(traveller, **plan) -> Travel:
    """Set off from the traveller's area. Raises Blocked."""
    return traveller.actions.start(Travel, **plan)


def parse_direction(word: str) -> str | None:
    word = ABBREVIATIONS.get(word, word)
    return word if word in COMPASS else None
