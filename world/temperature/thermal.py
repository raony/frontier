"""Body heat: how a creature's core temperature follows the air around it.

The body keeps its core at NORMAL_CORE while the air stays inside its comfort
band, shivering or sweating as needed. The band moves with insulation (fur,
clothing, measured in clo) and with how much heat the body produces (walking
warms, lying still does not). Outside the band the core drifts, about
COOL_RATE degrees per game hour for each degree beyond the band for a body of
REFERENCE_MASS (bigger bodies drift slower, smaller faster), and the core
temperature sets the stage of hypothermia or hyperthermia. A creature's
`metabolism` multiplies the heat it produces (and the food and water it burns).
"""

from __future__ import annotations

from evennia.utils.utils import lazy_property

from . import conditions  # noqa: F401  (registers the condition types)
from .ambient import ambient_temperature

CATEGORY = "thermal"
NORMAL_CORE = 37.0
CLO_SHIFT = 8.0
COLD_TOLERANCE = 8.0
HEAT_TOLERANCE = 6.0
COOL_RATE = 0.08
HEAT_RATE = 0.05
RECOVERY_RATE = 0.5
REWARM_RATE = 0.1
ACTIVITY_HEAT = {"resting": 0.0, "idle": 2.0, "active": 8.0}
MOST_EXERTION = 2.0
DEPLETED = 0.7
BASAL_HEAT = 6.0
REFERENCE_MASS = 60000
SEVERE_MARGIN = 10.0

HYPOTHERMIA_STAGES = ((35.0, 0), (32.0, 1), (28.0, 2), (24.0, 3))
HYPERTHERMIA_STAGES = ((38.5, 0), (40.5, 1), (43.0, 2))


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
        return ambient_temperature(self.obj.location)

    def part_insulation(self) -> dict[str, float]:
        """Local insulation (clo) on each body part, from everything worn over it."""
        body = self.obj.body
        slot_to_part = {slot: part.key for part in body.parts for slot in part.wear_slots}
        local = {part.key: 0.0 for part in body.parts}
        equipment = getattr(self.obj, "equipment", None)
        for item in equipment.all if equipment else []:
            covered = {slot_to_part[slot] for slot in equipment.get_slots_for(item) if slot in slot_to_part}
            for part_key in covered:
                local[part_key] += getattr(item, "insulation", 0.0) or 0.0
        return local

    @property
    def insulation(self) -> float:
        """Whole-body insulation in clo: natural fur or fat plus clothing, weighted by skin area."""
        parts = self.obj.body.parts
        total_area = sum(part.area for part in parts)
        clothing = 0.0
        if total_area > 0:
            local = self.part_insulation()
            clothing = sum(part.area * local[part.key] for part in parts) / total_area
        return self.obj.natural_insulation + clothing

    @property
    def activity(self) -> str:
        if self.obj.is_resting or self.obj.is_unconscious:
            return "resting"
        return "active" if self.obj.is_active else "idle"

    @property
    def heat_production(self) -> float:
        """Degrees of air the body's own heat makes up for: a faster metabolism burns
        hotter at rest and in motion."""
        metabolism = getattr(self.obj, "metabolism", 1.0) or 1.0
        activity = ACTIVITY_HEAT[self.activity]
        if self.activity == "active":
            idle = ACTIVITY_HEAT["idle"]
            activity = idle + (activity - idle) * min(MOST_EXERTION, self.obj.exertion)
        return activity * metabolism + BASAL_HEAT * (metabolism - 1.0)

    @property
    def comfort(self) -> float:
        """The air temperature this body feels neutral in right now."""
        return self.obj.thermoneutral - CLO_SHIFT * self.insulation - self.heat_production

    @property
    def inertia(self) -> float:
        """How sluggishly the core follows the air: heat is held by mass and lost
        through skin, so bigger bodies change temperature slower (mass^1/3)."""
        weight = getattr(self.obj, "weight", None)
        mass = (weight.value if weight is not None else 0) or getattr(self.obj, "default_weight", 0) or REFERENCE_MASS
        return (mass / REFERENCE_MASS) ** (1 / 3)

    @property
    def band(self) -> tuple[float, float]:
        """The air temperatures the body can cope with by shivering or sweating.

        A starving body has little to burn for shivering, and a parched one
        little to sweat, so each halves its side of the band.
        """
        comfort = self.comfort
        cold = COLD_TOLERANCE / 2 if self._need(self.obj, "hunger") >= DEPLETED else COLD_TOLERANCE
        heat = HEAT_TOLERANCE / 2 if self._need(self.obj, "thirst") >= DEPLETED else HEAT_TOLERANCE
        return comfort - cold, comfort + heat

    @staticmethod
    def _need(obj, name) -> float:
        """How far a need has gone towards its maximum, 0 to 1."""
        handler = getattr(obj, name, None)
        return handler.share if handler is not None else 0.0

    @property
    def feeling(self) -> str:
        """How warm the body feels. Cold and hot mean it is losing or gaining heat;
        inside the band it copes, at most feeling chilly or warm."""
        ambient = self.ambient
        low, high = self.band
        if ambient < low:
            return "freezing" if low - ambient >= SEVERE_MARGIN else "cold"
        if ambient > high:
            return "sweltering" if ambient - high >= SEVERE_MARGIN else "hot"
        difference = ambient - self.comfort
        if difference < -2:
            return "chilly"
        if difference > 3:
            return "warm"
        return "comfortable"

    def tick(self, hours: float) -> None:
        ambient = self.ambient
        low, high = self.band
        core = self.core
        inertia = self.inertia
        if ambient < low:
            core -= COOL_RATE * (low - ambient) * hours / inertia
        elif ambient > high:
            core += HEAT_RATE * (ambient - high) * hours / inertia
        elif core < NORMAL_CORE:
            warmth = ambient - low
            core = min(NORMAL_CORE, core + (RECOVERY_RATE + REWARM_RATE * warmth) * hours / inertia)
        elif core > NORMAL_CORE:
            core = max(NORMAL_CORE, core - RECOVERY_RATE * hours / inertia)
        self.core = core

    def update_conditions(self) -> None:
        health = getattr(self.obj, "health", None)
        if health is None:
            return
        core = self.core
        health.set_stage("hypothermia", hypothermia_stage(core))
        health.set_stage("hyperthermia", hyperthermia_stage(core))

    def reset(self) -> None:
        self.core = NORMAL_CORE


class ThermalMixin:
    """Body heat for a creature with a body. Tune per species:

    - thermoneutral: air temperature (C) a bare body lying still feels neutral in
    - natural_insulation: fur or blubber, in clo
    """

    thermoneutral = 28.0
    natural_insulation = 0.0

    @lazy_property
    def thermal(self) -> ThermalHandler:
        return ThermalHandler(self)
