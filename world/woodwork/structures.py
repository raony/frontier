"""What building leaves: a half-built site, a place to live in, furniture."""

from __future__ import annotations

from evennia import AttributeProperty, create_object
from evennia.utils.utils import lazy_property

from typeclasses.exits import Exit
from typeclasses.objects import Object
from typeclasses.rooms import SkylightManager
from world import gameclock
from world.climate.outdoors import UnderTheSkyMixin
from world.geography.places import LocalPlace
from world.physical.container import ContainerMixin

from .standing import CATEGORY, StandingMixin

STEADY_AIR = 12.0
INDOOR_DAYLIGHT = 0.5
INDOOR_MOONLIGHT = 0.2


class Fixture(StandingMixin, Object):
    """Built where it stands; nobody walks off with it."""

    default_weight = 30000
    default_volume = 300000

    def at_object_creation(self):
        super().at_object_creation()
        self.locks.add("get:false()")
        self.db.get_err_msg = "It isn't going anywhere."

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        return [*states, "falling apart"] if self.sags else states


class Bed(Fixture):
    """A frame strung with cord: `softness` is what it keeps from the ground, in clo."""

    lasts_days = AttributeProperty(default=2000.0, category=CATEGORY)
    softness = AttributeProperty(default=2.0, category="shelter")


class Chest(ContainerMixin, Fixture):
    """Holds a great deal, dry."""

    lasts_days = AttributeProperty(default=3000.0, category=CATEGORY)
    container_volume = AttributeProperty(default=150000)
    container_weight_limit = AttributeProperty(default=120000)
    container_rigid = AttributeProperty(default=True)


class BuildingSite(Object):
    """Something half built. Anyone can go on with it (`world.woodwork.building`)."""

    default_weight = 30000
    default_volume = 2000000
    blueprint_key = AttributeProperty(default="", category=CATEGORY)
    stage = AttributeProperty(default=0, category=CATEGORY)
    supplied = AttributeProperty(default=False, category=CATEGORY)
    minutes_done = AttributeProperty(default=0.0, category=CATEGORY)
    woods = AttributeProperty(default=list, category=CATEGORY)

    def at_object_creation(self):
        super().at_object_creation()
        self.locks.add("get:false()")
        self.db.get_err_msg = "It is built into the ground."

    def get_display_desc(self, looker, **kwargs):
        from .building import BLUEPRINTS, says_what_is_next

        blueprint = BLUEPRINTS.get(self.blueprint_key)
        return says_what_is_next(self, blueprint) if blueprint else super().get_display_desc(looker, **kwargs)


class IndoorLight(SkylightManager):
    """What daylight gets in by the door and the smoke hole."""

    @property
    def level(self) -> int:
        from world import moon

        return round(max(gameclock.sunlight_level() * INDOOR_DAYLIGHT, moon.moonlight_level() * INDOOR_MOONLIGHT))


class Dwelling(StandingMixin, UnderTheSkyMixin, LocalPlace):
    """A hut or a cabin one goes into: no rain or wind, and air that follows the weather only
    part of the way (`keeps_out`), warmed more than the open by a fire (`holds_heat`)."""

    keeps_out = AttributeProperty(default=0.3, category=CATEGORY)
    holds_heat = AttributeProperty(default=1.4, category=CATEGORY)
    bare_floor = True

    @lazy_property
    def light(self) -> IndoorLight:
        return IndoorLight(self)

    @property
    def climate_area(self):
        parent = self.parent
        return getattr(parent, "climate_area", parent)

    @property
    def weather(self):
        """None gets in."""
        return None

    @property
    def snow(self) -> float:
        return 0.0

    @property
    def air(self) -> float:
        if self.fixed_air is not None:
            return self.fixed_air
        outside = getattr(self.parent, "air", STEADY_AIR)
        return outside + (STEADY_AIR - outside) * self.keeps_out

    @air.setter
    def air(self, celsius: float | None) -> None:
        self.fixed_air = celsius

    def get_display_desc(self, looker, **kwargs):
        desc = super().get_display_desc(looker, **kwargs)
        return f"{desc} The roof sags; it needs repair." if self.sags else desc

    def fall_apart(self) -> None:
        """Whoever and whatever is inside ends up out in the open."""
        outside = self.parent
        name = self.key.lower()
        self.msg_contents(f"With a groan the {name} comes down around you. You scramble out.")
        if outside:
            outside.msg_contents(f"The {name} sags and falls apart.")
        for obj in list(self.contents):
            if obj.destination is None:
                obj.move_to(outside, quiet=True, move_type="teleport")
        for way in self.ways_in():
            way.delete()
        self.delete()

    def ways_in(self) -> list:
        return [way for way in (self.parent.exits if self.parent else []) if way.destination == self]


def raise_dwelling(area, blueprint, wood: str | None) -> Dwelling:
    """Set up the room of a finished dwelling, with the ways in and out of it."""
    place = create_object(Dwelling, key=blueprint.name.capitalize())
    place.db.desc = blueprint.desc
    place.parent_id = area.id
    place.kind_key = blueprint.key
    place.keeps_out, place.holds_heat = blueprint.keeps_out, blueprint.holds_heat
    words = [word for word in blueprint.name.split() if word != blueprint.key]
    create_object(
        Exit, key=blueprint.key, aliases=[f"enter {blueprint.key}", blueprint.name, *words], location=area, destination=place
    )
    create_object(Exit, key="out", aliases=["leave", "exit"], location=place, destination=area)
    return place
