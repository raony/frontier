"""Generated places: areas (a mile-wide cell of the map) and smaller places inside them."""

from __future__ import annotations

from evennia import AttributeProperty, create_object, search_tag

from typeclasses.exits import Exit
from typeclasses.rooms import ExternalRoom, Room

from .biomes import get_biome
from .generator import GENERATOR, build_context
from .lattice import ABBREVIATIONS, Hex, step_name
from .memory import known_routes, remember_route

CELL = "cell"
GEOGRAPHY = "geography"
SHORT = {word: short for short, word in ABBREVIATIONS.items()}


class Area(ExternalRoom):
    """An outdoor area about a mile across, generated the first time anyone gets there."""

    cell_key = AttributeProperty(default=None, category=GEOGRAPHY)
    region_key = AttributeProperty(default=None, category=GEOGRAPHY)
    biome_key = AttributeProperty(default=None, category=GEOGRAPHY)

    @property
    def cell(self) -> Hex | None:
        return Hex.from_key(self.cell_key) if self.cell_key else None

    @property
    def biome(self):
        return get_biome(self.biome_key)

    def at_object_receive(self, obj, source_location, move_type="move", **kwargs):
        super().at_object_receive(obj, source_location, move_type=move_type, **kwargs)
        if isinstance(source_location, Area) and source_location != self:
            remember_route(obj, source_location, self)


class LocalPlace(Room):
    """A smaller place inside an area, such as a cave or a thicket. `parent_id` is the
    place it lies within; places can nest."""

    parent_id = AttributeProperty(default=None, category=GEOGRAPHY)
    kind_key = AttributeProperty(default=None, category=GEOGRAPHY)

    @property
    def parent(self):
        from evennia import search_object

        found = search_object(f"#{self.parent_id}") if self.parent_id else []
        return found[0] if found else None


class OutdoorLocalPlace(LocalPlace, ExternalRoom):
    """A local place under the open sky: lit by the sun."""


WALKING_MINUTES = 20
KNOWN_WAY_FACTOR = 0.8


class AreaExit(Exit):
    """A mile's way between neighbouring areas: the effort and time of the land it leads
    into, a little quicker for someone who has walked it before."""

    def travel_seconds(self, mover) -> float:
        seconds = super().travel_seconds(mover)
        if self.destination.id in known_routes(mover).get(self.location.id, []):
            seconds *= KNOWN_WAY_FACTOR
        return seconds


def area_at(cell: Hex) -> Area | None:
    found = [obj for obj in search_tag(cell.key(), category=CELL) if isinstance(obj, Area)]
    return found[0] if found else None


def ensure_area(cell: Hex) -> Area | None:
    """The area at `cell`, generating it if nobody has been there yet. None off the map
    or where the land can't be walked (the sea)."""
    existing = area_at(cell)
    if existing:
        return existing
    context = build_context(cell)
    if context is None or not context.biome.passable:
        return None
    draft = GENERATOR.draft(context)
    area = create_object(Area, key=draft.name)
    area.db.desc = draft.desc
    area.cell_key = cell.key()
    area.region_key = context.region.key()
    area.biome_key = context.biome.key
    area.temperature = context.biome.temperature
    area.tags.add(cell.key(), category=CELL)
    for place in draft.places:
        add_local_place(area, place.kind, place.name, place.desc)
    return area


def add_local_place(parent, kind, name: str, desc: str) -> LocalPlace:
    typeclass = OutdoorLocalPlace if kind.outdoor else LocalPlace
    place = create_object(typeclass, key=name[0].upper() + name[1:])
    place.db.desc = desc
    place.parent_id = parent.id
    place.kind_key = kind.key
    place.temperature = kind.temperature if kind.temperature is not None else parent.temperature
    create_object(Exit, key=kind.key, aliases=[f"enter {kind.key}"], location=parent, destination=place)
    create_object(Exit, key="out", aliases=["leave", "exit"], location=place, destination=parent)
    return place


def connect(origin: Area, destination: Area) -> Exit:
    """The exit from `origin` to its neighbour `destination`, made (both ways) if missing."""
    existing = way_to(origin, destination)
    if existing:
        return existing
    there = step_name(origin.cell, destination.cell)
    back = step_name(destination.cell, origin.cell)
    exit_obj = create_object(AreaExit, key=there, aliases=[SHORT[there]], location=origin, destination=destination)
    exit_obj.tiredness_cost = destination.biome.effort
    exit_obj.travel_minutes = WALKING_MINUTES * destination.biome.pace
    if not way_to(destination, origin):
        back_exit = create_object(AreaExit, key=back, aliases=[SHORT[back]], location=destination, destination=origin)
        back_exit.tiredness_cost = origin.biome.effort
        back_exit.travel_minutes = WALKING_MINUTES * origin.biome.pace
    return exit_obj


def way_to(origin, destination):
    return next((obj for obj in origin.exits if obj.destination == destination), None)
