"""Generated places: areas (a mile-wide cell of the map) and smaller places inside them."""

from __future__ import annotations

import random

from evennia import AttributeProperty, create_object, search_tag
from evennia.utils.utils import iter_to_str

from typeclasses.exits import Exit
from typeclasses.rooms import ExternalRoom, Room

from world.climate.outdoors import UnderTheSkyMixin

from world.woodwork.species import growing_in

from .biomes import get_biome
from .generator import GENERATOR, build_context
from .lattice import ABBREVIATIONS, Hex, region_center, region_of, step_name
from . import proximity
from .memory import known_routes, remember_route, remember_water
from .noticing import has_noticed, look_for_feature
from .worldmap import region_feature

CELL = "cell"
WADING_SLOTS = ("left foot", "right foot", "left leg", "right leg")
GEOGRAPHY = "geography"
SHORT = {word: short for short, word in ABBREVIATIONS.items()}


class Area(UnderTheSkyMixin, ExternalRoom):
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

    @property
    def land_forage(self):
        from .forage import LandForage

        return LandForage(self)

    @property
    def land_wood(self):
        from .forage import LandWood

        return LandWood(self)

    uses_spots = True

    @property
    def feature(self) -> str | None:
        """What marks the region, if this is the area it stands in."""
        cell = self.cell
        if cell is None or cell != region_center(region_of(cell)):
            return None
        return region_feature(region_of(cell))

    @property
    def plain_name(self) -> str:
        """What it is called by someone who hasn't noticed its feature."""
        names = self.biome.names or (self.biome.key.capitalize(),)
        return random.Random(self.cell_key).choice(names)

    def get_display_name(self, looker=None, **kwargs):
        name = super().get_display_name(looker, **kwargs)
        if looker is None or not hasattr(looker, "attributes") or has_noticed(looker, self):
            return name
        return name.replace(self.key, self.plain_name, 1)

    def get_display_desc(self, looker, **kwargs):
        desc = super().get_display_desc(looker, **kwargs)
        if not has_noticed(looker, self):
            desc = desc.replace(f"Close by you see {self.feature}. ", "")
        trees = [species.key for species in growing_in(self)]
        if not trees:
            return desc
        verb = "grows" if len(trees) == 1 else "grow"
        return f"{desc} {iter_to_str(trees).capitalize()} {verb} here."

    def get_display_exits(self, looker, **kwargs):
        """The ways out, naming where each leads when the looker has walked it."""
        exits = self.filter_visible(self.contents_get(content_type="exit"), looker, **kwargs)
        known = known_routes(looker).get(self.id, [])
        names = []
        for exit_obj in exits:
            name = exit_obj.get_display_name(looker, **kwargs)
            destination = exit_obj.destination
            if destination is not None and destination.id in known:
                name = f"{name} (to {destination.get_display_name(looker, **kwargs)})"
            names.append(name)
        return f"|wExits:|n {iter_to_str(names, endsep=', and')}" if names else ""

    def at_object_receive(self, obj, source_location, move_type="move", **kwargs):
        super().at_object_receive(obj, source_location, move_type=move_type, **kwargs)
        look_for_feature(obj, self)
        if move_type == "traverse" and isinstance(source_location, Area) and source_location != self:
            remember_route(obj, source_location, self)
        if move_type == "traverse":
            self.wade(obj)
        proximity.arrive(obj)
        proximity.look_about(obj, quiet=True)
        self.show_water(obj)
        if proximity.tracks_sight(obj):
            from .marks import renew_marks_in

            renew_marks_in(obj, self)
        proximity.get_noticed(obj, quiet=True)
        self.alarm_wildlife(obj)
        if move_type in ("drop", "throw") and source_location is not None:
            dropper = proximity.on_the_ground(source_location)
            if dropper.location == self and move_type == "drop":
                proximity.join([obj], dropper)
            elif dropper.location == self:
                proximity.watch(dropper, obj)

    def wade(self, walker) -> None:
        """Marshy ground wets the feet and legs of whoever walks in."""
        wading = getattr(self.biome, "wading", 0.0)
        if wading and hasattr(walker, "wet") and not getattr(walker, "mount", None):
            walker.wet.soak(wading, slots=WADING_SLOTS)

    def show_water(self, newcomer) -> None:
        """Someone who can see remembers the fresh water here."""
        from .finds import water_sources_in

        if proximity.tracks_sight(newcomer) and proximity.can_look(newcomer):
            for source in water_sources_in(self):
                remember_water(newcomer, source)

    def alarm_wildlife(self, newcomer) -> None:
        """Wild animals here may spot whoever just came in (a wild newcomer looks about
        once it has arrived, in its own `at_post_move`)."""
        for creature in self.contents:
            if creature != newcomer and getattr(creature, "wild", False) and creature.notices(newcomer):
                creature.flee()

    def at_object_leave(self, obj, destination, **kwargs):
        super().at_object_leave(obj, destination, **kwargs)
        proximity.leave_spot(obj)
        if proximity.tracks_sight(obj):
            from world.creatures.wildlife import fade_unseen_in

            fade_unseen_in(self, excluding=obj)

    def filter_visible(self, obj_list, looker, **kwargs):
        visible = super().filter_visible(obj_list, looker, **kwargs)
        if kwargs.get("near_only"):
            return [obj for obj in visible if proximity.together(looker, obj)]
        return visible

    def get_display_characters(self, looker, **kwargs):
        """Who is here with you, then what you make out farther off, grouped by who is together."""
        creatures = self.filter_visible(self.contents_get(content_type="character"), looker, **kwargs)
        things = self.filter_visible(self.contents_get(content_type="object"), looker, **kwargs)
        large = [obj for obj in things if not proximity.together(looker, obj)]
        near = [obj for obj in creatures if proximity.together(looker, obj)]
        groups: dict[str, list] = {}
        alone = []
        for obj in creatures + large:
            if obj in near or proximity.together(looker, obj):
                continue
            spot = proximity.spot_of(obj)
            if spot is None:
                alone.append(obj)
            else:
                groups.setdefault(spot, []).append(obj)

        def counted(objs):
            shown = [obj.get_display_name(looker, **kwargs) for obj in objs]
            return [f"{name} ({shown.count(name)})" if shown.count(name) > 1 else name for name in dict.fromkeys(shown)]

        def names(objs):
            return iter_to_str(counted(objs))

        lines = []
        if near:
            lines.append(f"|wHere with you:|n {names(near)}")
        for group in [group for group in groups.values() if len(group) == 1]:
            alone.extend(group)
        distant = [
            names(group) + (" together" if len(counted(group)) > 1 else "") for group in groups.values() if len(group) > 1
        ] + counted(alone)
        if distant:
            lines.append("|wIn the distance:|n " + "; ".join(distant))
        return "\n".join(lines)

    def get_display_things(self, looker, **kwargs):
        """Only the small things right by you can be made out."""
        return super().get_display_things(looker, near_only=True, **kwargs)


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


class OutdoorLocalPlace(UnderTheSkyMixin, LocalPlace, ExternalRoom):
    """A local place under the open sky: lit by the sun, with the weather of the area it
    lies in, or what gets in of it."""

    @property
    def climate_area(self):
        parent = self.parent
        return getattr(parent, "climate_area", parent)

    @property
    def let_in(self) -> tuple[float, float]:
        biome = getattr(self.climate_area, "biome", None)
        kind = next((kind for kind in biome.places if kind.key == self.kind_key), None) if biome else None
        return (kind.rain, kind.wind) if kind else (1.0, 1.0)


KNOWN_WAY_FACTOR = 0.8
SNOW_THAT_DOUBLES = 40.0
SLOWEST_IN_SNOW = 2.0


class AreaExit(Exit):
    """A mile's way between neighbouring areas: the effort and time of the land it leads
    into, a little quicker for someone who has walked it before and slower in snow."""

    way_minutes = AttributeProperty(default=None, category=GEOGRAPHY)

    @property
    def travel_minutes(self) -> float:
        """What a mile of the land it leads into takes, unless a builder set it (a road)."""
        return self.way_minutes or self.destination.biome.mile_minutes

    @travel_minutes.setter
    def travel_minutes(self, minutes: float) -> None:
        self.way_minutes = minutes

    @property
    def tiredness_cost(self) -> float:
        return self.destination.biome.mile_effort

    @property
    def snow_factor(self) -> float:
        snow = getattr(self.destination, "snow", 0.0)
        return min(SLOWEST_IN_SNOW, 1 + snow / SNOW_THAT_DOUBLES)

    @property
    def effort(self) -> float:
        return super().effort * self.snow_factor

    def travel_seconds(self, mover) -> float:
        seconds = super().travel_seconds(mover) * self.snow_factor
        if self.destination.id in known_routes(mover).get(self.location.id, []):
            seconds *= KNOWN_WAY_FACTOR
        return seconds


def area_at(cell: Hex) -> Area | None:
    found = [obj for obj in search_tag(cell.key(), category=CELL) if isinstance(obj, Area)]
    return found[0] if found else None


def starting_area() -> Area | None:
    """Where new players begin: the middle of the map. None if there is no map."""
    return ensure_area(region_center(Hex(0, 0)))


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
    if kind.temperature is not None:
        place.temperature = kind.temperature
    create_object(Exit, key=kind.key, aliases=[f"enter {kind.key}"], location=parent, destination=place)
    create_object(Exit, key="out", aliases=["leave", "exit"], location=place, destination=parent)
    chance = random.Random(f"{parent.key}:{parent.id}:{kind.key}")
    for inner in kind.inside:
        if chance.random() < inner.chance:
            add_local_place(place, inner, inner.name, inner.desc)
    return place


def connect(origin: Area, destination: Area) -> Exit:
    """The exit from `origin` to its neighbour `destination`, made (both ways) if missing."""
    existing = way_to(origin, destination)
    if existing:
        return existing
    there = step_name(origin.cell, destination.cell)
    back = step_name(destination.cell, origin.cell)
    exit_obj = create_object(AreaExit, key=there, aliases=[SHORT[there]], location=origin, destination=destination)
    if not way_to(destination, origin):
        create_object(AreaExit, key=back, aliases=[SHORT[back]], location=destination, destination=origin)
    return exit_obj


def way_to(origin, destination):
    return next((obj for obj in origin.exits if obj.destination == destination), None)
