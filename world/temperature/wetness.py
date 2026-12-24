"""Getting wet and drying off.

Every garment has its own wetness, 0 (dry) to 1 (it holds all it can); so does bare skin or
fur. Rain soaks the outermost thing over each part of the body, and only what that can't
hold gets through to the next; sweat soaks from the skin out, and wading from the feet up.
Wet things keep less warmth in (a garment keeps `kept_when_wet` of its insulation when
soaked) and what evaporates off the skin chills it (`chill`).

Clothes dry on the body, faster in warm air and wind and much faster by a fire, as do
clothes lying or carried by it; laid aside elsewhere they dry slowly by themselves.
"""

from __future__ import annotations

from evennia import AttributeProperty
from evennia.utils.utils import lazy_property

from world import gameclock
from world.climate.outdoors import reaching
from world.geography import proximity

CATEGORY = "wetness"
SOAKED_PER_MM = 0.2
SNOW_WETS = 0.25
SWEAT_TO_SOAK = 1200.0
DRIES_ALONE = 0.04
DRIES_WORN = 0.08
DRIES_PER_DEGREE = 0.006
DRIES_BY_WIND = 0.15
DRIES_BY_FIRE = 0.6
SKIN_DRIES = 4.0
CHILL_PER_AREA = 120.0
UNDER_CLOTHES = 0.4
LEVELS = (0.12, 0.4, 0.75)
GARMENT_WORDS = ("", "damp", "wet", "soaking wet")
FEELINGS = ("", "You are a little damp.", "Your clothes are wet.", "You are soaked to the skin.")
GETTING_WET = ("", "You are getting damp.", "You are getting wet.", "You are soaked to the skin.")
DRY_AGAIN = "You are dry again."


def level_of(wetness: float) -> int:
    return sum(1 for limit in LEVELS if wetness >= limit)


class SoakableMixin:
    """A garment that gets wet. `kept_when_wet` is how much of its warmth it keeps soaked
    (wool more than linen); `repels` how much of the rain runs off it; `holds_sweat` how badly
    sweat gets out through it, next to ordinary cloth."""

    kept_when_wet = 0.3
    repels = 0.0
    holds_sweat = 1.0
    stored_wetness = AttributeProperty(default=0.0, category=CATEGORY)
    wet_as_of = AttributeProperty(default=0.0, category=CATEGORY)

    @property
    def wetness(self) -> float:
        stored = self.stored_wetness
        if not stored:
            return 0.0
        hours = max(0.0, gameclock.now_seconds() - self.wet_as_of) / 3600
        return max(0.0, stored - DRIES_ALONE * hours)

    @wetness.setter
    def wetness(self, value: float) -> None:
        value = min(1.0, max(0.0, value))
        if value or self.stored_wetness:
            self.stored_wetness = value
            self.wet_as_of = gameclock.now_seconds()

    @property
    def warmth(self) -> float:
        """Its insulation (clo) as wet as it is."""
        return (self.insulation or 0.0) * (1 - (1 - self.kept_when_wet) * self.wetness)

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        word = GARMENT_WORDS[level_of(self.wetness)]
        return [*states, word] if word else states


def fire_near(creature) -> bool:
    location = creature.location
    return location is not None and any(
        getattr(obj, "heat", 0) and getattr(obj, "light", None) and obj.light.is_lit and proximity.together(creature, obj)
        for obj in location.contents
    )


class WetnessHandler:
    """How wet a creature and its clothes are."""

    def __init__(self, obj):
        self.obj = obj

    @property
    def skin(self) -> float:
        """Wetness of its fur, or of the skin it leaves bare."""
        return self.obj.attributes.get("skin", default=0.0, category=CATEGORY)

    @skin.setter
    def skin(self, value: float) -> None:
        value = min(1.0, max(0.0, value))
        if value != self.skin:
            self.obj.attributes.add("skin", value, category=CATEGORY)

    @property
    def garments(self) -> list:
        """What it wears that can get wet, outermost first."""
        equipment = getattr(self.obj, "equipment", None)
        worn = [item for item in equipment.all if isinstance(item, SoakableMixin)] if equipment else []
        return sorted(worn, key=equipment.layer_of, reverse=True) if worn else []

    def layers(self) -> list[tuple[float, list]]:
        """For each part of the body, its share of the skin and what covers it, outermost first."""
        body, equipment = self.obj.body, getattr(self.obj, "equipment", None)
        garments = [(item, set(equipment.get_slots_for(item))) for item in self.garments]
        return [
            (part.area, [item for item, slots in garments if slots & set(part.wear_slots) and (item.insulation or 0) > 0])
            for part in body.parts
            if part.area
        ]

    @property
    def value(self) -> float:
        """How wet it is all over, 0 to 1: fur or bare skin, and what is next to the rest."""
        total = sum(area for area, _covers in self.layers()) or 1.0
        wet = sum(
            area * (sum(item.wetness for item in covers) / len(covers) if covers else self.skin)
            for area, covers in self.layers()
        )
        return wet / total

    @property
    def level(self) -> int:
        return level_of(self.value)

    @property
    def label(self) -> str:
        return FEELINGS[self.level]

    @property
    def chill(self) -> float:
        """Watts lost to water evaporating off the skin and the clothes next to it."""
        thermal = self.obj.thermal
        wet = sum(
            area * (UNDER_CLOTHES * covers[-1].wetness if covers else self.skin * (1 - self.obj.sheds_water))
            for area, covers in self.layers()
        )
        return CHILL_PER_AREA * thermal.skin * wet

    def soak(self, amount: float, slots=None) -> None:
        """Water falls on it, enough to soak `amount` of a garment on every part (or only on
        the parts with one of `slots`)."""
        taken: dict = {}
        shares: dict = {}
        bare = bare_area = 0.0
        body, equipment = self.obj.body, getattr(self.obj, "equipment", None)
        garments = [(item, set(equipment.get_slots_for(item))) for item in self.garments]
        for part in body.parts:
            if not part.area or (slots is not None and not set(part.wear_slots) & set(slots)):
                continue
            flow = amount
            for item, covered in garments:
                if not covered & set(part.wear_slots) or not (item.insulation or 0):
                    continue
                flow *= 1 - item.repels
                held = min(flow, 1 - item.wetness)
                taken[item] = taken.get(item, 0.0) + part.area * held
                shares[item] = shares.get(item, 0.0) + part.area
                flow -= held
                if flow <= 0:
                    break
            bare += part.area * flow
            bare_area += part.area
        for item, held in taken.items():
            item.wetness = item.wetness + held / self.area_under(item)
        if bare_area:
            self.skin = self.skin + bare / bare_area * (1 - self.obj.sheds_water)

    def area_under(self, item) -> float:
        slots = set(self.obj.equipment.get_slots_for(item))
        return sum(part.area for part in self.obj.body.parts if slots & set(part.wear_slots)) or 1.0

    def sweat(self, grams: float) -> None:
        """Sweat soaks what lies next to the skin."""
        inner = {covers[-1] for _area, covers in self.layers() if covers}
        for item in inner:
            item.wetness = item.wetness + grams / SWEAT_TO_SOAK

    def drying(self) -> float:
        """How much of a garment dries in an hour here."""
        weather = reaching(self.obj)
        rate = DRIES_WORN + DRIES_PER_DEGREE * max(0.0, self.obj.thermal.ambient)
        if weather is not None:
            rate *= 1 + DRIES_BY_WIND * weather.wind
        if fire_near(self.obj):
            rate += DRIES_BY_FIRE
        return rate

    def drying_things(self) -> list:
        """What it wears, and what garments it carries or has lying by it at a fire."""
        found = list(self.garments)
        if fire_near(self.obj):
            around = [*self.obj.contents, *(o for o in self.obj.location.contents if proximity.together(self.obj, o))]
            found.extend(obj for obj in around if isinstance(obj, SoakableMixin) and obj not in found)
        return found

    def tick(self, hours: float, sweated: float = 0.0) -> None:
        before = self.level
        weather = reaching(self.obj)
        rained = weather is not None and weather.falling
        if sweated:
            self.sweat(sweated)
        if rained:
            self.soak(SOAKED_PER_MM * weather.rain * hours * (SNOW_WETS if weather.snowing else 1.0))
        if not rained or fire_near(self.obj):
            rate = self.drying()
            for item in self.drying_things():
                if item.wetness:
                    item.wetness = item.wetness - rate * hours
            self.skin = self.skin - SKIN_DRIES * rate * hours
        self.tell(before)

    def tell(self, before: int) -> None:
        now = self.level
        if now == before or not getattr(self.obj, "is_aware", True):
            return
        if now > before:
            self.obj.msg(GETTING_WET[now])
        elif now == 0:
            self.obj.msg(DRY_AGAIN)

    def reset(self) -> None:
        self.skin = 0.0
        for item in self.garments:
            item.wetness = 0.0


class WetnessMixin:
    """Lets a creature get wet. `sheds_water` is how much of it runs off its coat."""

    sheds_water = 0.0

    @lazy_property
    def wet(self) -> WetnessHandler:
        return WetnessHandler(self)
