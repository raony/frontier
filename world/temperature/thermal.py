"""Body heat as a balance of watts: what the body makes against what it loses.

- Made: a basal rate that grows with mass, times what the body is doing (asleep 0.9,
  lying 1.0, standing 1.3, walking over open plains 3.7) and its `metabolism`; in the
  cold, shivering adds up to SHIVER basal rates, paid for in kilocalories.
- Lost as dry heat: through the skin, which opens or closes its vessels, then through
  fur and clothing (clo) and the layer of air around them, thinner in wind. Someone
  too warm loosens their clothes, which then keep in LOOSENED of what they do closed.
- Lost to the ground when lying on it out in the land (`on_the_ground`), and to water
  drying off wet skin and clothes (`world.temperature.wetness`).
- Lost by sweat: as much as is needed, up to what clothing lets out and the air takes
  up, paid for in water. Animals pant or sweat through their coat (`cooling`).

The body adjusts all that to keep its core at NORMAL_CORE. What it cannot balance is
stored in it or taken from it, and moves the core by its heat capacity; the core sets
the stage of hypothermia or hyperthermia.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from evennia.utils.utils import lazy_property

from world.climate.outdoors import reaching, weather_at

from . import conditions  # noqa: F401  (registers the condition types)
from .ambient import air_around, felt_temperature
from .wetness import WetnessMixin

CATEGORY = "thermal"
NORMAL_CORE = 37.0
HEAT_CAPACITY = 3500.0
BASAL_PER_MASS = 4.08
SKIN_PER_MASS = 0.1
CLO = 0.155
STILL_AIR = 0.11
LYING_SHARE = 0.25
BARE_GROUND = 0.03
WET_FUR_LOSES = 0.6
RADIATION = 4.5
CONVECTION = 8.3
WIND_AT_THE_BODY = 0.5
SKIN_OPEN = 0.02
SKIN_CLOSED = 0.12
SHIVER = 1.0
SHIVERS_ABOVE = 32.0
SWEAT_PER_AREA = 400.0
SWEAT_HELD_BY_CLO = 0.8
DRY_AIR = 0.5
DAMP_AIR_TAKES_LESS = 0.9
LOOSENED = 0.5
WATT_HOURS_PER_GRAM = 0.675
KCAL_PER_WATT_HOUR = 0.86
STANDING = 1.3
LYING = 1.0
ASLEEP = 0.9
WALKING_EXTRA = 2.4
MOST_EXERTION = 2.0
SETTLING_HOURS = 0.5
STEP_HOURS = 1 / 6
DEPLETED = 0.7
ROUNDING = 1e-6
AIR_SPAN = (-80.0, 60.0)
CHILLY = 0.15
WARM = 0.7
SEVERE = 0.75

HYPOTHERMIA_STAGES = ((35.0, 0), (32.0, 1), (28.0, 2), (24.0, 3))
HYPERTHERMIA_STAGES = ((39.2, 0), (40.3, 1), (42.5, 2))


def hypothermia_stage(core: float) -> int | None:
    stage = None
    for threshold, index in HYPOTHERMIA_STAGES:
        if core < threshold or (index == 3 and core <= threshold):
            stage = index
    return stage


def hyperthermia_stage(core: float) -> int | None:
    stage = None
    for threshold, index in HYPERTHERMIA_STAGES:
        if core >= threshold:
            stage = index
    return stage


def air_layer(wind: float) -> float:
    """What the air around the body insulates (m2 K / W): less the more it moves."""
    return min(STILL_AIR, 1 / (RADIATION + CONVECTION * (WIND_AT_THE_BODY * wind) ** 0.6))


def wind_on(creature) -> float:
    """The wind (m/s) that gets to `creature`."""
    weather = reaching(creature)
    return weather.wind if weather is not None else 0.0


@dataclass(frozen=True)
class Balance:
    """The body's heat flows right now, in watts."""

    made: float
    least_lost: float
    most_lost: float
    shiver: float
    sweat: float

    def settle(self, wanted: float) -> tuple[float, float, float]:
        """Make the body lose `wanted` watts as nearly as it can: (lost, shivered, sweated)."""
        if wanted < self.least_lost:
            shivered = min(self.shiver, self.least_lost - wanted)
            return self.least_lost - shivered, shivered, 0.0
        if wanted > self.most_lost:
            sweated = min(self.sweat, wanted - self.most_lost)
            return self.most_lost + sweated, 0.0, sweated
        return wanted, 0.0, 0.0


class ThermalHandler:
    def __init__(self, obj):
        self.obj = obj

    @property
    def core(self) -> float:
        return self.obj.attributes.get("core_temperature", default=NORMAL_CORE, category=CATEGORY)

    @core.setter
    def core(self, value: float) -> None:
        self.obj.attributes.add("core_temperature", round(value, 3), category=CATEGORY)
        self.update_conditions()

    @property
    def ambient(self) -> float:
        """The air around the body."""
        return air_around(self.obj)

    @property
    def felt_air(self) -> float:
        """The air and the sun on the body, which is what its heat goes by."""
        return felt_temperature(self.obj)

    def part_insulation(self) -> dict[str, float]:
        """Local insulation (clo) on each body part, from everything worn over it, as wet as it is."""
        return self._over_parts(lambda item: getattr(item, "warmth", 0.0) or 0.0)

    def _over_parts(self, measure) -> dict[str, float]:
        """`measure` of every garment, added up over each part of the body it covers."""
        body = self.obj.body
        slot_to_part = {slot: part.key for part in body.parts for slot in part.wear_slots}
        local = {part.key: 0.0 for part in body.parts}
        equipment = getattr(self.obj, "equipment", None)
        for item in equipment.all if equipment else []:
            covered = {slot_to_part[slot] for slot in equipment.get_slots_for(item) if slot in slot_to_part}
            for part_key in covered:
                local[part_key] += measure(item)
        return local

    @property
    def clothing(self) -> float:
        """Clothing in clo, weighted by the skin it covers."""
        return self._by_skin(self.part_insulation())

    @property
    def stuffiness(self) -> float:
        """Clothing as it holds sweat in: linen lets it through, wool less, hide hardly."""
        return self._by_skin(self._over_parts(lambda item: (getattr(item, "warmth", 0.0) or 0.0) * getattr(item, "holds_sweat", 1.0)))

    def _by_skin(self, local: dict[str, float]) -> float:
        parts = self.obj.body.parts
        total_area = sum(part.area for part in parts)
        if total_area <= 0:
            return 0.0
        return sum(part.area * local[part.key] for part in parts) / total_area

    @property
    def insulation(self) -> float:
        """Whole-body insulation in clo: natural fur or fat plus clothing."""
        return self.fur + self.clothing

    @property
    def fur(self) -> float:
        """Fur or fat (clo), which keeps in less when wet."""
        return self.obj.natural_insulation * (1 - WET_FUR_LOSES * self.obj.wet.skin)

    @property
    def activity(self) -> str:
        if self.obj.is_resting or self.obj.is_unconscious:
            return "resting"
        return "active" if self.obj.is_active else "idle"

    @property
    def mass(self) -> float:
        """Kilograms of body."""
        weight = getattr(self.obj, "weight", None)
        grams = (weight.value if weight is not None else 0) or getattr(self.obj, "default_weight", 0) or 60000
        return grams / 1000

    @property
    def skin(self) -> float:
        """Square metres of skin."""
        return SKIN_PER_MASS * self.mass ** (2 / 3)

    @property
    def basal(self) -> float:
        """Watts made lying still."""
        return BASAL_PER_MASS * self.mass**0.75 * (getattr(self.obj, "metabolism", 1.0) or 1.0)

    @property
    def heat_production(self) -> float:
        """Watts the body makes doing what it does now."""
        activity = self.activity
        if activity == "resting":
            effort = ASLEEP if getattr(self.obj, "is_asleep", False) else LYING
        elif activity == "active":
            effort = STANDING + WALKING_EXTRA * min(MOST_EXERTION, self.obj.exertion)
        else:
            effort = STANDING
        return self.basal * effort

    def most_sweat(self, air: float) -> float:
        """Watts that sweating (or panting) can carry off into `air`."""
        if self.obj.cooling is not None:
            most = self.basal * self.obj.cooling
        else:
            most = self.skin * SWEAT_PER_AREA / (1 + SWEAT_HELD_BY_CLO * LOOSENED * self.stuffiness)
        most *= min(1.0, max(0.0, (50.0 - air) / 25.0)) * self.air_takes_up()
        return most / 2 if self._need(self.obj, "thirst") >= DEPLETED else most

    def air_takes_up(self) -> float:
        """How much of the sweat the air still takes up: less the damper it is."""
        weather = reaching(self.obj)
        return 1.0 if weather is None else 1 - DAMP_AIR_TAKES_LESS * max(0.0, weather.humidity - DRY_AIR)

    def balance(self, air: float | None = None, core: float | None = None) -> Balance:
        air = self.felt_air if air is None else air
        around = air_layer(wind_on(self.obj))
        core = self.core if core is None else core
        fur, clothing = CLO * self.fur, CLO * self.clothing
        gradient = (core - air) * self.skin
        lying, under = self.on_the_ground()

        def flow(resistance):
            return gradient * ((1 - lying) / (resistance + around) + lying / (resistance + under))

        chill = self.obj.wet.chill if air < core else 0.0
        flows = sorted((flow(SKIN_CLOSED + fur + clothing) + chill, flow(SKIN_OPEN + fur + LOOSENED * clothing) + chill))
        shiver = self.basal * SHIVER if core >= SHIVERS_ABOVE else 0.0
        if self._need(self.obj, "hunger") >= DEPLETED:
            shiver /= 2
        return Balance(self.heat_production, flows[0], flows[1], shiver, self.most_sweat(air))

    def on_the_ground(self) -> tuple[float, float]:
        """Lying out in the land: the share of the skin on the ground, and what lies
        between them (m2 K / W)."""
        from world.climate.shelter import bedding_under

        if self.activity != "resting" or weather_at(self.obj.location) is None:
            return 0.0, STILL_AIR
        return LYING_SHARE, BARE_GROUND + CLO * bedding_under(self.obj)

    @staticmethod
    def _need(obj, name) -> float:
        """How far a need has gone towards its maximum, 0 to 1."""
        handler = getattr(obj, name, None)
        return handler.share if handler is not None else 0.0

    def surplus(self, air: float) -> float:
        """Watts a body at its normal core gains (+) or loses (-) in `air` for good."""
        balance = self.balance(air, NORMAL_CORE)
        return balance.made - balance.settle(balance.made)[0]

    def _air_where(self, too_cold) -> float:
        """The air temperature where `too_cold(air)` stops being true."""
        low, high = AIR_SPAN
        for _ in range(40):
            middle = (low + high) / 2
            low, high = (middle, high) if too_cold(middle) else (low, middle)
        return (low + high) / 2

    @property
    def band(self) -> tuple[float, float]:
        """The coldest and hottest air the body can keep up with, by shivering or sweating."""
        return (
            self._air_where(lambda air: self.surplus(air) < 0),
            self._air_where(lambda air: self.surplus(air) < ROUNDING),
        )

    @property
    def comfort(self) -> float:
        """The air this body needs neither shiver nor sweat in, with its skin half open."""

        def loses_more(air):
            balance = self.balance(air, NORMAL_CORE)
            return (balance.least_lost + balance.most_lost) / 2 > balance.made

        return self._air_where(loses_more)

    @property
    def feeling(self) -> str:
        """How warm the body feels. Cold and hot mean it is losing or gaining heat for good;
        while it copes, at most chilly (shivering) or warm (sweating hard)."""
        balance = self.balance(core=NORMAL_CORE)
        short = balance.least_lost - balance.made
        if short > 0:
            if short > balance.shiver:
                return "freezing" if short > balance.shiver + SEVERE * self.basal else "cold"
            return "chilly" if short > CHILLY * self.basal else "comfortable"
        over = balance.made - balance.most_lost
        if over > balance.sweat:
            return "sweltering" if over > balance.sweat + SEVERE * self.basal else "hot"
        return "warm" if over > WARM * balance.sweat else "comfortable"

    def tick(self, hours: float) -> None:
        core = self.core
        capacity = HEAT_CAPACITY * self.mass / 3600
        shivered = sweated = 0.0
        steps = max(1, math.ceil(hours / STEP_HOURS - 1e-6))
        step = hours / steps
        air = self.felt_air
        for _ in range(steps):
            balance = self.balance(air, core)
            settling = capacity * (NORMAL_CORE - core) / max(SETTLING_HOURS, step)
            lost, shiver, sweat = balance.settle(balance.made - settling)
            core += (balance.made - lost) * step / capacity
            shivered += shiver * step
            sweated += sweat * step
        self.core = core
        self.pay_for(shivered, sweated)
        self.obj.wet.tick(hours, sweated / WATT_HOURS_PER_GRAM if self.obj.cooling is None else 0.0)

    def pay_for(self, shivered: float, sweated: float) -> None:
        """Shivering (watt hours) burns food, sweating water."""
        for need, amount in (("hunger", shivered * KCAL_PER_WATT_HOUR), ("thirst", sweated / WATT_HOURS_PER_GRAM)):
            handler = getattr(self.obj, need, None)
            if handler is not None and amount > 0:
                handler.increase(amount)

    def update_conditions(self) -> None:
        health = getattr(self.obj, "health", None)
        if health is None:
            return
        core = self.core
        health.set_stage("hypothermia", hypothermia_stage(core))
        health.set_stage("hyperthermia", hyperthermia_stage(core))

    def reset(self) -> None:
        self.core = NORMAL_CORE
        self.obj.wet.reset()


class ThermalMixin(WetnessMixin):
    """Body heat for a creature with a body. Tune per species:

    - natural_insulation: fur or blubber, in clo
    - cooling: the most it loses by panting or sweating through its coat, in basal
      rates; None for bare skin that sweats (people)
    """

    natural_insulation = 0.0
    cooling: float | None = None

    @lazy_property
    def thermal(self) -> ThermalHandler:
        return ThermalHandler(self)
