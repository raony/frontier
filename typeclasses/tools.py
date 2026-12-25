"""Simple tools, weapons and materials: a stone, a stone knife, a spear, fibres, cord."""

from evennia import AttributeProperty

from world import gameclock
from world.living.foods import spoiling_speed
from world.temperature.ambient import base_temperature
from world.woodwork.species import SPECIES

from .objects import Item

CATEGORY = "tool"
SHARP = "sharp"
CARCASS_KEEPS_DAYS = 2.0
DULL = 0.3
BLUNT_WORKS = 0.4
NEARLY_GONE = 0.15
A_POLE = ("a pole", "typeclasses.timber.Pole")
A_CORD = ("a cord", "typeclasses.tools.Cord")


class Tool(Item):
    """`fighting_power` is how hard it hits in a fight (1.0 a spear). `hunting_power` is how well it brings game down (1.0 a good spear, 0 not at all);
    `ammunition` the typeclass of what it shoots, from afar, if it does, and `shots` what to
    call them;
    `fells_big_game` whether it can kill more than small animals. A `sharp` one cuts.
    `felling` and `lopping` are how fast it brings down trees and cuts poles, 1.0 being a
    stone axe. `wood` is the kind it is made of, which matters to a spear or a bow
    (`wood_as`, one of the traits of `Species`).

    It wears with use (`world.toolcare`): a full `edge` lasts `edge_hours` of work (0 for tools
    without one) and the whole tool `lasts_hours` (0 for ever). It is sharpened with a stone or
    a blade (`honed_with`), at `honing_costs`, and mended with the parts in `mended_with`; what
    is of `steel` and has no such parts only a smith can mend."""

    sharp = False
    fighting_power = 0.3
    hunting_power = AttributeProperty(default=0.0, category=CATEGORY)
    fells_big_game = AttributeProperty(default=False, category=CATEGORY)
    ammunition = None
    shots = ""
    felling = 0.0
    lopping = 0.0
    wood_as = ""
    wood = AttributeProperty(default=None, category=CATEGORY)
    edge = AttributeProperty(default=1.0, category=CATEGORY)
    soundness = AttributeProperty(default=1.0, category=CATEGORY)
    edge_hours = 0.0
    lasts_hours = 0.0
    honed_with = "stone"
    honing_costs = 0.04
    mended_with: tuple[tuple[str, str], ...] = ()
    steel = False

    @property
    def broken(self) -> bool:
        return self.soundness <= 0

    @property
    def is_dull(self) -> bool:
        return bool(self.edge_hours) and self.edge < DULL

    @property
    def can_be_mended(self) -> bool:
        return bool(self.mended_with)

    @property
    def keenness(self) -> float:
        """How well it cuts now next to when it was sharp."""
        return BLUNT_WORKS + (1 - BLUNT_WORKS) * self.edge if self.edge_hours else 1.0

    @property
    def force(self) -> float:
        """How hard it strikes now next to when it was sharp."""
        return 0.5 + 0.5 * self.keenness

    def works(self, attribute: str) -> float:
        """How fast it does `felling` or `lopping` in the state it is in."""
        return 0.0 if self.broken else getattr(self, attribute) * self.keenness

    def wear_out(self, minutes: float) -> None:
        if self.edge_hours:
            self.edge = max(0.0, self.edge - minutes / 60 / self.edge_hours)
        if self.lasts_hours:
            left = self.soundness - minutes / 60 / self.lasts_hours
            self.soundness = left if left > 1e-6 else 0.0

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        if self.broken:
            return [*states, "broken"]
        if self.soundness < NEARLY_GONE:
            states = [*states, "falling apart"]
        return [*states, "dull"] if self.is_dull else states

    def set_wood(self, key: str) -> None:
        """Made of this kind of wood, for better or worse."""
        self.wood = key
        self.db.desc = f"It is made of {key}."
        if self.wood_as:
            self.hunting_power = round(self.hunting_power * getattr(SPECIES[key], self.wood_as), 3)

    def ammunition_of(self, creature):
        """What `creature` has at hand to shoot with it, if it shoots."""
        from world.living.selfcare import carried

        if self.ammunition is None:
            return None
        return next((obj for obj in carried(creature) if obj.is_typeclass(self.ammunition, exact=False)), None)

    def is_ready(self, creature) -> bool:
        """Whether it is any use for hunting now: a bow without arrows isn't."""
        return not self.broken and self.hunting_power > 0 and (self.ammunition is None or self.ammunition_of(creature) is not None)

    def at_object_creation(self):
        super().at_object_creation()
        if self.sharp:
            self.tags.add(SHARP, category=CATEGORY)


class Stone(Tool):
    """Fits the hand: thrown at small game, or knapped into a blade."""

    stackable = True
    default_weight = 400
    default_volume = 160
    hunting_power = AttributeProperty(default=0.6, category=CATEGORY)


class StoneKnife(Tool):
    sharp = True
    lopping = 0.5
    edge_hours = 5.0
    lasts_hours = 40.0
    fighting_power = 0.5
    default_weight = 200
    default_volume = 100


class Spear(Tool):
    wood_as = "shaft"
    edge_hours = 8.0
    lasts_hours = 40.0
    honed_with = "blade"
    fighting_power = 1.0
    default_weight = 1200
    default_volume = 1500
    hunting_power = AttributeProperty(default=1.0, category=CATEGORY)
    fells_big_game = AttributeProperty(default=True, category=CATEGORY)


class HardenedSpear(Spear):
    """Its point is charred hard over a fire."""

    edge_hours = 12.0
    fighting_power = 1.1
    hunting_power = AttributeProperty(default=1.15, category=CATEGORY)


class StoneTippedSpear(Spear):
    edge_hours = 12.0
    lasts_hours = 50.0
    honed_with = "stone"
    mended_with = (A_CORD,)
    default_weight = 1500
    fighting_power = 1.25
    hunting_power = AttributeProperty(default=1.35, category=CATEGORY)


class StoneAxe(Tool):
    """Fells trees, slowly, and cuts."""

    sharp = True
    felling = 1.0
    lopping = 1.0
    edge_hours = 8.0
    lasts_hours = 60.0
    mended_with = (A_POLE, A_CORD)
    fighting_power = 0.8
    default_weight = 1300
    default_volume = 1200


class SteelAxe(Tool):
    """Smith's work: bites deep and keeps its edge."""

    sharp = True
    felling = 2.5
    lopping = 1.8
    edge_hours = 40.0
    lasts_hours = 1500.0
    honing_costs = 0.002
    mended_with = (A_POLE,)
    steel = True
    fighting_power = 1.0
    default_weight = 1500
    default_volume = 1200


class Machete(Tool):
    """A long, heavy blade of steel: clears brush and cuts poles in no time, and in need a
    small tree."""

    sharp = True
    felling = 0.6
    lopping = 3.0
    edge_hours = 30.0
    lasts_hours = 1500.0
    honing_costs = 0.002
    steel = True
    fighting_power = 0.9
    default_weight = 700
    default_volume = 700


class Arrow(Item):
    stackable = True
    default_weight = 40
    default_volume = 100


class Bow(Tool):
    """Shoots arrows from well out of reach."""

    fighting_power = 0.2
    default_weight = 700
    default_volume = 1200
    ammunition = "typeclasses.tools.Arrow"
    shots = "arrows"
    lasts_hours = 60.0
    mended_with = (A_CORD,)
    wood_as = "bow"
    hunting_power = AttributeProperty(default=1.2, category=CATEGORY)
    fells_big_game = AttributeProperty(default=True, category=CATEGORY)


class Sling(Tool):
    """Throws stones hard enough for small game, from a distance."""

    fighting_power = 0.1
    default_weight = 80
    default_volume = 80
    ammunition = "typeclasses.tools.Stone"
    shots = "stones"
    lasts_hours = 60.0
    mended_with = (A_CORD,)
    hunting_power = AttributeProperty(default=0.9, category=CATEGORY)


class Fibres(Item):
    """A bundle of plant fibres, to be twisted into cord."""

    stackable = True

    default_weight = 100
    default_volume = 300


class Clay(Item):
    """A lump of river clay, to be shaped and fired."""

    stackable = True

    default_weight = 1500
    default_volume = 900


class Cord(Item):
    """A few arm's lengths of twisted cord."""

    stackable = True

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
    """Something to cut with, however dull; not once it is broken."""
    return obj.tags.has(SHARP, category=CATEGORY) and not getattr(obj, "broken", False)
