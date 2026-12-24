"""Simple tools, weapons and materials: a stone, a stone knife, a spear, fibres, cord."""

from evennia import AttributeProperty

from world import gameclock
from world.living.foods import spoiling_speed
from world.temperature.ambient import base_temperature

from .objects import Item

CATEGORY = "tool"
SHARP = "sharp"
CARCASS_KEEPS_DAYS = 2.0


class Tool(Item):
    """`fighting_power` is how hard it hits in a fight (1.0 a spear). `hunting_power` is how well it brings game down (1.0 a good spear, 0 not at all);
    `ammunition` the typeclass of what it shoots, from afar, if it does;
    `fells_big_game` whether it can kill more than small animals. A `sharp` one cuts."""

    sharp = False
    fighting_power = 0.3
    hunting_power = AttributeProperty(default=0.0, category=CATEGORY)
    fells_big_game = AttributeProperty(default=False, category=CATEGORY)
    ammunition = None

    def ammunition_of(self, creature):
        """What `creature` has at hand to shoot with it, if it shoots."""
        from world.living.selfcare import carried

        if self.ammunition is None:
            return None
        return next((obj for obj in carried(creature) if obj.is_typeclass(self.ammunition, exact=False)), None)

    def is_ready(self, creature) -> bool:
        """Whether it is any use for hunting now: a bow without arrows isn't."""
        return self.hunting_power > 0 and (self.ammunition is None or self.ammunition_of(creature) is not None)

    def at_object_creation(self):
        super().at_object_creation()
        if self.sharp:
            self.tags.add(SHARP, category=CATEGORY)


class Stone(Tool):
    """Fits the hand: thrown at small game, or knapped into a blade."""

    default_weight = 400
    default_volume = 160
    hunting_power = AttributeProperty(default=0.6, category=CATEGORY)


class StoneKnife(Tool):
    sharp = True
    fighting_power = 0.5
    default_weight = 200
    default_volume = 100


class Spear(Tool):
    fighting_power = 1.0
    default_weight = 1200
    default_volume = 1500
    hunting_power = AttributeProperty(default=1.0, category=CATEGORY)
    fells_big_game = AttributeProperty(default=True, category=CATEGORY)


class HardenedSpear(Spear):
    """Its point is charred hard over a fire."""

    fighting_power = 1.1
    hunting_power = AttributeProperty(default=1.15, category=CATEGORY)


class StoneTippedSpear(Spear):
    default_weight = 1500
    fighting_power = 1.25
    hunting_power = AttributeProperty(default=1.35, category=CATEGORY)


class StoneAxe(Tool):
    """Fells small trees, and cuts."""

    sharp = True
    fighting_power = 0.8
    default_weight = 1300
    default_volume = 1200


class Arrow(Item):
    default_weight = 40
    default_volume = 100


class Bow(Tool):
    """Shoots arrows from well out of reach."""

    fighting_power = 0.2
    default_weight = 700
    default_volume = 1200
    ammunition = "typeclasses.tools.Arrow"
    hunting_power = AttributeProperty(default=1.2, category=CATEGORY)
    fells_big_game = AttributeProperty(default=True, category=CATEGORY)


class Sling(Tool):
    """Throws stones hard enough for small game, from a distance."""

    fighting_power = 0.1
    default_weight = 80
    default_volume = 80
    ammunition = "typeclasses.tools.Stone"
    hunting_power = AttributeProperty(default=0.9, category=CATEGORY)


class Fibres(Item):
    """A bundle of plant fibres, to be twisted into cord."""

    default_weight = 100
    default_volume = 300


class Clay(Item):
    """A lump of river clay, to be shaped and fired."""

    default_weight = 1500
    default_volume = 900


class Cord(Item):
    """A few arm's lengths of twisted cord."""

    default_weight = 50
    default_volume = 50


class Carcass(Item):
    """A dead animal, before it is butchered."""

    species = AttributeProperty(default="hare", category="carcass")
    killed_at = AttributeProperty(default=None, category="carcass")

    def at_object_creation(self):
        super().at_object_creation()
        self.killed_at = gameclock.now_seconds()

    @property
    def spoiled(self) -> float:
        """How far its meat has gone off, 0 to 1 (rotten)."""
        if self.killed_at is None:
            return 0.0
        days = max(0.0, gameclock.now_seconds() - self.killed_at) / 86400
        return days * spoiling_speed(base_temperature(self.location)) / CARCASS_KEEPS_DAYS

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        return [*states, "rotten"] if self.spoiled >= 1 else states


def is_sharp(obj) -> bool:
    return obj.tags.has(SHARP, category=CATEGORY)
