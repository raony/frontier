"""A roof of branches over your head and something soft to lie on.

A lean-to keeps most of the rain and the wind off whoever is by it, and off their fire. How it
is built, ages and is repaired is in `world.woodwork`. Lying on the bare ground draws heat out of you and makes for
poor sleep; bedding (dry grass, leaves, a hide) under you stops that.
"""

from __future__ import annotations

from evennia import AttributeProperty

from typeclasses.objects import Item, Object
from world.geography import proximity
from world.woodwork.standing import StandingMixin

from .outdoors import reaching, weather_at

CATEGORY = "shelter"
MOST_BEDDING = 3.0
BARE_GROUND_SLEEP = 0.8
BARE_FLOOR_SLEEP = 0.9
RAINED_ON_SLEEP = 0.6


class Shelter(StandingMixin, Object):
    """A lean-to of branches and leaves."""

    default_weight = 30000
    default_volume = 2000000
    lets_in = (0.05, 0.3)
    lasts_days = AttributeProperty(default=20.0, category="building")

    def at_object_creation(self):
        super().at_object_creation()
        self.locks.add("get:false()")
        self.db.get_err_msg = "It is built into the ground."
        self.db.desc = "Branches lean against each other under a roof of leaves, open on one side."
        self.tags.add("shelter", category=CATEGORY)


class Bedding(Item):
    """Something to lie on: `softness` is what it keeps from the ground, in clo."""

    stackable = True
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
        bare = getattr(creature.location, "bare_floor", False) and not bedding_under(creature)
        return BARE_FLOOR_SLEEP if bare else 1.0
    if reaching(creature).falling:
        return RAINED_ON_SLEEP
    return 1.0 if bedding_under(creature) > 0 else BARE_GROUND_SLEEP


def shelter_by(creature):
    """The lean-to a creature is by, if any."""
    return next(
        (obj for obj in creature.location.contents if isinstance(obj, Shelter) and proximity.together(creature, obj)),
        None,
    )
