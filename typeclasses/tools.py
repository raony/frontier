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
    `fells_big_game` whether it can kill more than small animals. A `sharp` one cuts."""

    sharp = False
    fighting_power = 0.3
    hunting_power = AttributeProperty(default=0.0, category=CATEGORY)
    fells_big_game = AttributeProperty(default=False, category=CATEGORY)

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
