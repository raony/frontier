"""Things a search turns up out of the land itself, rather than something lost.

`search for firewood` gathers deadwood (the area's `land_wood`); `search for water`
finds a fresh water source, which then stays in the area for everyone. Both can be
tried by feel in the dark, at DARK_FACTOR of the chance.
"""

from __future__ import annotations

import random

from evennia import create_object

from world.actions.seek import skill_value
from world.utils import a, narrate
from world.woodwork.species import growing_in

from . import proximity
from .lattice import region_of
from .memory import remember_water
from .worldmap import forage_quality, water_quality

DARK_FACTOR = 0.5
SKILL_BONUS = 0.1
MIN_QUALITY = 0.5
FIBRE_QUALITY = 1.0
CLAY_WATER = 2.0
HERB_LORE = 0.1


class LandFind:
    """Something an area may give a searcher: set `words` (what you search for) and
    implement `available`, `base_chance` and `found`."""

    words: tuple[str, ...] = ()
    gathered = False
    nothing_here = "There's none of that to be found here."

    def __init__(self, area):
        self.area = area

    @classmethod
    def wanted(cls, looking_for: str) -> bool:
        return looking_for.lower().strip() in cls.words

    def available(self) -> bool:
        return False

    def base_chance(self) -> float:
        return 0.0

    def chance(self, actor, dark: bool = False) -> float:
        chance = self.base_chance() + SKILL_BONUS * skill_value(actor, "searching")
        return min(1.0, chance * (DARK_FACTOR if dark else 1.0))

    def found(self, actor) -> None:
        raise NotImplementedError


class FirewoodFind(LandFind):
    """Deadwood lying about: an armful of one to three pieces, as rich as the land."""

    gathered = True
    words = ("firewood", "wood", "deadwood", "sticks", "branches", "kindling")
    nothing_here = "There's no deadwood left lying about here; give it time."

    @property
    def land(self):
        return self.area.land_wood

    def available(self) -> bool:
        land = self.land
        return land.available and not land.is_depleted

    def base_chance(self) -> float:
        return 0.3 + 0.2 * (self.land.quality - 1)

    def found(self, actor) -> None:
        land = self.land
        pieces = min(random.randint(1, land.quality), int(land.left))
        location = actor.location
        kinds = growing_in(self.area)
        dropped = 0
        for _ in range(pieces):
            wood = create_object("typeclasses.light.Firewood", key="firewood", location=None)
            if kinds:
                wood.set_wood(random.choice(kinds).key)
            holding = getattr(actor, "held_items", None)
            if holding is not None and holding.has_room_for(wood):
                wood.move_to(actor, quiet=True)
            else:
                wood.move_to(location, quiet=True)
                proximity.join([wood], actor)
                dropped += 1
        land.take(pieces)
        amount = "a piece" if pieces == 1 else f"{pieces} pieces"
        location.msg_contents(f"$You() $conj(gather) {amount} of firewood.", from_obj=actor)
        if dropped:
            actor.msg("Your hands are full, so you pile the rest at your feet.")


class WaterFind(LandFind):
    """Fresh water: a creek, a spring, a pool. Once found it stays, seen by all."""

    words = ("water", "fresh water", "stream", "creek", "spring", "brook")
    nothing_here = "There's no fresh water to be found here."

    @property
    def quality(self) -> float:
        cell = getattr(self.area, "cell", None)
        return water_quality(region_of(cell)) if cell is not None else 0.0

    @property
    def names(self) -> tuple[str, ...]:
        biome = getattr(self.area, "biome", None)
        return biome.water_sources if biome else ()

    def available(self) -> bool:
        return self.quality >= MIN_QUALITY and bool(self.names) and not water_sources_in(self.area)

    def base_chance(self) -> float:
        return 0.15 + 0.2 * (max(1, min(round(self.quality), 3)) - 1)

    def found(self, actor) -> None:
        name = random.choice(self.names)
        key = name.split(" ", 1)[1] if name.startswith(("a ", "an ")) else name
        source = create_object(
            "world.physical.liquid.WaterSource", key=key, aliases=["water", *key.split()[-1:]], location=self.area
        )
        proximity.approach(actor, source)
        remember_water(actor, source)
        self.area.msg_contents("$You() $conj(find) $obj(source).", from_obj=actor, mapping={"source": source})


class LooseFind(LandFind):
    """Something small there is always more of: set `key`, `typeclass`, `odds`."""

    gathered = True
    key = ""
    typeclass = ""
    odds = 0.5

    def available(self) -> bool:
        return True

    def base_chance(self) -> float:
        return self.odds

    def found(self, actor) -> None:
        thing = create_object(self.typeclass, key=self.key, location=None)
        holding = getattr(actor, "held_items", None)
        if holding is not None and holding.has_room_for(thing):
            thing.move_to(actor, quiet=True)
        else:
            thing.move_to(actor.location, quiet=True)
            proximity.join([thing], actor)
        narrate(actor, "$You() $conj(find) $you(thing).", thing=a(thing))


class StoneFind(LooseFind):
    """A stone that fits the hand."""

    words = ("stone", "stones", "rock", "rocks", "pebble", "pebbles")
    key = "stone"
    typeclass = "typeclasses.tools.Stone"


class FibreFind(LooseFind):
    """Nettles, or reeds in a marsh, to beat fibres out of."""

    words = ("fibres", "fibre", "fibers", "fiber", "nettles", "reeds", "plant fibres", "stalks")
    typeclass = "typeclasses.timber.Stalks"
    nothing_here = "Nothing that would make cord grows here."

    def available(self) -> bool:
        return forage_quality(region_of(self.area.cell)) >= FIBRE_QUALITY

    def found(self, actor) -> None:
        wet = getattr(self.area, "biome_key", None) == "marsh"
        self.key = "bundle of reeds" if wet else "bundle of nettles"
        super().found(actor)


class BeddingFind(LooseFind):
    """Dry grass, bracken or leaves, to lie on."""

    words = ("bedding", "dry grass", "grass", "leaves", "dry leaves", "straw", "bracken")
    key = "heap of dry grass"
    typeclass = "world.climate.shelter.Bedding"
    odds = 0.8
    nothing_here = "Nothing soft grows here."

    def available(self) -> bool:
        return forage_quality(region_of(self.area.cell)) >= FIBRE_QUALITY


class ClayFind(LooseFind):
    """Clay from a bank, where there is water about."""

    words = ("clay", "mud")
    key = "lump of clay"
    typeclass = "typeclasses.tools.Clay"
    odds = 0.4
    nothing_here = "It is too dry here for clay."

    def available(self) -> bool:
        return water_quality(region_of(self.area.cell)) >= CLAY_WATER or bool(water_sources_in(self.area))


class HerbFind(LooseFind):
    """Healing plants: the land decides which, and knowing plants (foraging) helps."""

    words = ("herbs", "herb", "yarrow", "moss", "willow", "willow bark", "medicine", "healing herbs")
    odds = 0.12
    nothing_here = "No healing herbs grow here."
    GROWS = {
        "plains": ("yarrow",),
        "hills": ("yarrow",),
        "forest": ("dry moss", "willow bark"),
        "marsh": ("dry moss", "willow bark"),
    }
    TYPES = {
        "yarrow": "world.health.treatment.Yarrow",
        "dry moss": "world.health.treatment.Moss",
        "willow bark": "world.health.treatment.WillowBark",
    }

    def growing(self) -> tuple[str, ...]:
        return self.GROWS.get(getattr(self.area, "biome_key", None), ())

    def available(self) -> bool:
        return bool(self.growing()) and getattr(self.area, "snow", 0) < 10

    def base_chance(self) -> float:
        return self.odds

    def chance(self, actor, dark: bool = False) -> float:
        return min(1.0, super().chance(actor, dark) + HERB_LORE * skill_value(actor, "foraging"))

    def found(self, actor) -> None:
        self.key = random.choice(self.growing())
        self.typeclass = self.TYPES[self.key]
        super().found(actor)


LAND_FINDS = (FirewoodFind, WaterFind, StoneFind, FibreFind, BeddingFind, ClayFind, HerbFind)


def water_sources_in(area) -> list:
    return [obj for obj in area.contents if obj.is_typeclass("world.physical.liquid.WaterSource", exact=False)]


def land_find_for(area, looking_for: str):
    """The land find `looking_for` asks for in `area`, if any."""
    if not looking_for or not hasattr(area, "land_wood"):
        return None
    return next((find(area) for find in LAND_FINDS if find.wanted(looking_for)), None)
