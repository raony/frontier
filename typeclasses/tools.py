"""Simple tools, weapons and materials: a stone, a stone knife, a spear, fibres, cord."""

from evennia import AttributeProperty

from .objects import Item

CATEGORY = "tool"
SHARP = "sharp"


class Tool(Item):
    """`hunting_power` is how well it brings game down (1.0 a good spear, 0 not at all);
    `fells_big_game` whether it can kill more than small animals. A `sharp` one cuts."""

    sharp = False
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
    default_weight = 200
    default_volume = 100


class Spear(Tool):
    default_weight = 1200
    default_volume = 1500
    hunting_power = AttributeProperty(default=1.0, category=CATEGORY)
    fells_big_game = AttributeProperty(default=True, category=CATEGORY)


class Fibres(Item):
    """A bundle of plant fibres, to be twisted into cord."""

    default_weight = 100
    default_volume = 300


class Cord(Item):
    """A few arm's lengths of twisted cord."""

    default_weight = 50
    default_volume = 50


class Carcass(Item):
    """A dead animal, before it is butchered."""

    species = AttributeProperty(default="hare", category="carcass")


def is_sharp(obj) -> bool:
    return obj.tags.has(SHARP, category=CATEGORY)
