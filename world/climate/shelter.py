"""A roof of branches over your head and something soft to lie on.

A lean-to keeps most of the rain and the wind off whoever is by it, and off their fire. It
falls apart after LASTS_DAYS. Lying on the bare ground draws heat out of you and makes for
poor sleep; bedding (dry grass, leaves, a hide) under you stops that.
"""

from __future__ import annotations

from evennia import AttributeProperty, create_object
from evennia.utils.search import search_tag

from typeclasses.objects import Item, Object
from world import gameclock
from world.actions import Action, ActionFailed
from world.geography import proximity
from world.utils import DisplayNameWrapper

from .outdoors import reaching, weather_at

CATEGORY = "shelter"
BUILD_MINUTES = 60
PIECES_NEEDED = 4
LASTS_DAYS = 20
MOST_BEDDING = 3.0
BARE_GROUND_SLEEP = 0.8
RAINED_ON_SLEEP = 0.6


class Shelter(Object):
    """A lean-to of branches and leaves."""

    default_weight = 30000
    default_volume = 2000000
    lets_in = (0.05, 0.3)
    built_at = AttributeProperty(default=0.0, category=CATEGORY)

    def at_object_creation(self):
        super().at_object_creation()
        self.locks.add("get:false()")
        self.db.get_err_msg = "It is built into the ground."
        self.db.desc = "Branches lean against each other under a roof of leaves, open on one side."
        self.tags.add("shelter", category=CATEGORY)
        self.built_at = gameclock.now_seconds()


class Bedding(Item):
    """Something to lie on: `softness` is what it keeps from the ground, in clo."""

    default_weight = 1500
    default_volume = 15000
    softness = AttributeProperty(default=1.0, category=CATEGORY)


def bedding_under(creature) -> float:
    """What the creature would be lying on here, in clo, from what lies by it."""
    location = creature.location
    if location is None:
        return 0.0
    by_it = (obj for obj in location.contents if obj != creature and proximity.together(creature, obj))
    return min(MOST_BEDDING, sum(getattr(obj, "softness", 0.0) or 0.0 for obj in by_it))


def sleep_quality(creature) -> float:
    """How much sleep an hour of lying here gives next to a good bed. Indoors it is good."""
    if weather_at(creature.location) is None:
        return 1.0
    if reaching(creature).falling:
        return RAINED_ON_SLEEP
    return 1.0 if bedding_under(creature) > 0 else BARE_GROUND_SLEEP


class BuildShelter(Action):
    """Put up a lean-to out of PIECES_NEEDED pieces of wood; trees around spare you half."""

    noun = "building a shelter"
    exertion = 0.6

    def wood_needed(self) -> int:
        biome = getattr(self.actor.location, "biome", None)
        return PIECES_NEEDED // 2 if biome is not None and not biome.open_sight else PIECES_NEEDED

    def wood(self) -> list:
        from world.light.commands import is_firewood
        from world.living.selfcare import carried

        actor = self.actor
        location = actor.location
        if weather_at(location) is None:
            raise ActionFailed("There is no need for a shelter here.")
        if shelter_by(actor):
            raise ActionFailed("There is already a shelter here.")
        lying = [obj for obj in location.contents if proximity.together(actor, obj)]
        found = [obj for obj in (*lying, *carried(actor)) if is_firewood(obj)]
        needed = self.wood_needed()
        if len(found) < needed:
            raise ActionFailed(f"You need {needed} pieces of wood to build a shelter; you have {len(found)}.")
        return found[:needed]

    def at_begin(self) -> float:
        self.wood()
        return BUILD_MINUTES * 60

    def at_step(self) -> None:
        actor = self.actor
        for piece in self.wood():
            piece.delete()
        shelter = create_object(Shelter, key="lean-to", aliases=["shelter"], location=actor.location)
        proximity.join([shelter], actor)
        actor.practise("crafting", BUILD_MINUTES / 60)
        actor.location.msg_contents("$You() $conj(build) a lean-to of branches and leaves.", from_obj=actor)


def shelter_by(creature):
    """The lean-to a creature is by, if any."""
    return next(
        (obj for obj in creature.location.contents if isinstance(obj, Shelter) and proximity.together(creature, obj)),
        None,
    )


def wear_down_shelters() -> None:
    """Old lean-tos fall apart."""
    for shelter in search_tag("shelter", category=CATEGORY):
        if gameclock.now_seconds() - shelter.built_at < LASTS_DAYS * 86400:
            continue
        if shelter.location:
            name = DisplayNameWrapper(shelter, command_narration=True)
            shelter.location.msg_contents("The $obj(shelter) sags and falls apart.", mapping={"shelter": name})
        shelter.delete()
