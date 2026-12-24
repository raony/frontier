"""Wounds: what can happen to a part of the body, how it bleeds, festers and heals.

Each wound is a record on the creature: its `kind`, the `part`, how bad it is (`severity`,
0 to 1), how much it bleeds (grams an hour), how dirty it is and how infected, and whether it
has been bandaged or splinted. The conditions the player feels follow from it.

- Blood runs until it clots or is bandaged; losing a third of it knocks you out and
  LETHAL_BLOOD_SHARE kills. It comes back over weeks.
- A dirty wound may get infected; an infection grows for days, brings a fever, and kills if
  nothing is done. Cleaning it, herbs and rest turn it back.
- Wounds heal over days, faster at rest, slower when starving and not at all while
  infected; a broken bone hardly heals without a splint.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from evennia.utils.utils import lazy_property

from .conditions import PART, ConditionType, Stage, register
from .illness import FEVER

CATEGORY = "injuries"
BLOOD_PER_KG = 65.0
BLOOD_SHARES = (0.12, 0.22, 0.33, 0.45)
BLOOD_BACK_PER_DAY = 0.03
BANDAGED_BLEEDS = 0.1
STAGE_AT = (0.0, 0.35, 0.7)
INFECTS_IN_HOURS = 60.0
INFECTION_PER_DAY = 0.35
BODY_FIGHTS = 0.1
CLEAN_ENOUGH = 0.12
CLEAN_CLEARS = 0.2
FIGHT_AT_REST = 0.08
FEVER_FROM = 0.45
INFECTION_AT = (0.1, 0.4, 0.7)
REST_HEALS = 1.5
STARVED_HEALS = 0.5
UNSPLINTED_HEALS = 0.3
LIMB = "limb"
HAND, HEAD, TRUNK = "hand", "head", "trunk"


def region_of_body(part: str) -> str:
    """What a part is for, which decides what a wound there does."""
    if "leg" in part or "foot" in part:
        return LIMB
    if "arm" in part or "hand" in part:
        return HAND
    return HEAD if part == "head" else TRUNK


IMPAIRS = {
    LIMB: (
        {"movement_factor": 1.1, "slowness": 1.05},
        {"movement_factor": 1.5, "slowness": 1.4, "abilities": {"agility": 0.75}},
        {"movement_factor": 2.5, "slowness": 2.2, "abilities": {"agility": 0.4}},
    ),
    HAND: (
        {"grip": 0.95},
        {"grip": 0.6, "abilities": {"strength": 0.85, "agility": 0.9}},
        {"grip": 0.3, "abilities": {"strength": 0.65, "agility": 0.75}},
    ),
    HEAD: (
        {"abilities": {"perception": 0.95}},
        {"abilities": {"perception": 0.75, "agility": 0.8}},
        {"abilities": {"perception": 0.5, "agility": 0.5, "strength": 0.8}, "stupor": 8},
    ),
    TRUNK: (
        {"abilities": {"endurance": 0.95}},
        {"abilities": {"endurance": 0.7, "strength": 0.8, "agility": 0.85}},
        {"abilities": {"endurance": 0.4, "strength": 0.5, "agility": 0.6}},
    ),
}


def impairment(part: str, stage: int) -> dict:
    return IMPAIRS[region_of_body(part)][stage]


@dataclass(frozen=True)
class WoundKind:
    """`bleeds` grams an hour at its worst, clotting to half in `clots` hours; `dirt` as it
    comes; `heals_days` for the worst of it; a `bone` needs a splint."""

    key: str
    bleeds: float = 0.0
    clots: float = 0.6
    dirt: float = 0.0
    heals_days: float = 14.0
    bone: bool = False


CUT = WoundKind("cut", bleeds=700, clots=0.8, dirt=0.25)
BITE = WoundKind("bite", bleeds=600, clots=0.7, dirt=0.7, heals_days=18)
BRUISE = WoundKind("bruise", heals_days=8)
SPRAIN = WoundKind("sprain", heals_days=12)
FRACTURE = WoundKind("fracture", heals_days=45, bone=True)
BURN = WoundKind("burn", dirt=0.3, heals_days=20)
FROSTBITE = WoundKind("frostbite", dirt=0.1, heals_days=20)
KINDS = {kind.key: kind for kind in (CUT, BITE, BRUISE, SPRAIN, FRACTURE, BURN, FROSTBITE)}

WORDS = {
    "cut": ("You have a small cut on your {part}.", "A nasty gash runs across your {part}.", "Your {part} is cut to the bone."),
    "bite": ("Your {part} is scratched and bitten.", "Your {part} is badly bitten.", "Your {part} is torn open."),
    "bruise": ("Your {part} is bruised.", "Your {part} is badly bruised and swollen.", "Your {part} is battered black and blue."),
    "sprain": ("Your {part} is sore.", "You have sprained your {part}; it hurts to use.", "Your {part} is badly sprained and swollen."),
    "fracture": ("A bone in your {part} is cracked.", "Your {part} is broken.", "Your {part} is badly broken; the bone is out of place."),
    "burn": ("Your {part} is burnt.", "Your {part} is badly burnt and blistered.", "The skin of your {part} is burnt through."),
    "frostbite": (
        "Your {part} has gone white and numb.",
        "Your {part} is frostbitten, hard and waxy.",
        "Your {part} is frozen through and turning black.",
    ),
}
HEALED = {
    "cut": "The cut on your {part} has healed.",
    "bite": "The bite on your {part} has healed.",
    "bruise": "The bruise on your {part} is gone.",
    "sprain": "Your {part} no longer hurts.",
    "fracture": "The bone in your {part} has knitted.",
    "burn": "The burn on your {part} has healed.",
    "frostbite": "Feeling has come back to your {part} for good.",
}

for kind in KINDS.values():
    register(
        ConditionType(
            key=kind.key,
            name=kind.key,
            scope=PART,
            cured=HEALED[kind.key],
            stages=tuple(Stage(f"{kind.key} {index}", words, onset=words) for index, words in enumerate(WORDS[kind.key])),
            by_part=impairment,
        )
    )

BLEEDING = register(
    ConditionType(
        key="bleeding",
        name="bleeding",
        scope=PART,
        cured="Your {part} has stopped bleeding.",
        stages=(
            Stage("bleeding", "Your {part} is bleeding.", onset="Blood wells up on your {part}."),
            Stage(
                "bleeding hard",
                "Blood is pouring from your {part}; it needs a bandage.",
                onset="Blood pours from your {part}!",
                easing="The bleeding from your {part} slows.",
            ),
        ),
    )
)
BLEEDS_AT = (15.0, 200.0)

BLOOD_LOSS = register(
    ConditionType(
        key="blood loss",
        name="blood loss",
        cured="The colour has come back to your face.",
        stages=(
            Stage(
                "pale",
                "You are pale and light-headed from loss of blood.",
                onset="You feel light-headed; you have lost a lot of blood.",
                easing="You feel a little stronger; your blood is coming back.",
                effects={"abilities": {"endurance": 0.8, "strength": 0.9}},
            ),
            Stage(
                "faint",
                "You are cold, faint and weak from loss of blood.",
                onset="Cold sweat breaks out; the world goes grey at the edges.",
                easing="The world stops swaying.",
                effects={
                    "abilities": {"endurance": 0.45, "strength": 0.6, "agility": 0.7, "perception": 0.8},
                    "stupor": 12,
                },
            ),
            Stage(
                "bled out",
                "You have lost too much blood.",
                onset="Your sight narrows to nothing and you fall.",
                effects={"unconscious": True},
            ),
            Stage("fatal", "", effects={"unconscious": True, "lethal": True}),
        ),
    )
)

INFECTION = register(
    ConditionType(
        key="infection",
        name="infection",
        scope=PART,
        cured="The redness around the wound on your {part} is gone.",
        stages=(
            Stage("inflamed", "The wound on your {part} is red, hot and sore.", onset="The wound on your {part} is getting red and hot.",
                  easing="The wound on your {part} looks better, though it is still sore."),
            Stage("festering", "The wound on your {part} festers and stinks.", onset="Pus oozes from the wound on your {part}.",
                  easing="The wound on your {part} festers less.",
                  effects={"abilities": {"endurance": 0.8}, "per_hour": {"tiredness": 0.5}}),
            Stage("poisoned", "Dark streaks run from the wound on your {part}; your blood is poisoned.",
                  onset="Dark streaks spread from the wound on your {part}. Without help this will kill you.",
                  effects={"abilities": {"endurance": 0.5, "strength": 0.6}, "per_hour": {"tiredness": 1.5}, "stupor": 8}),
            Stage("fatal", "", effects={"unconscious": True, "lethal": True}),
        ),
    )
)


def stage_at(value: float, limits) -> int | None:
    reached = sum(1 for limit in limits if value >= limit)
    return reached - 1 if reached else None


class InjuryHandler:
    """The wounds of a creature and the blood it has lost."""

    def __init__(self, obj):
        self.obj = obj

    @property
    def wounds(self) -> list[dict]:
        return [dict(wound) for wound in self.obj.attributes.get("wounds", default=[], category=CATEGORY)]

    def _save(self, wounds: list[dict]) -> None:
        self.obj.attributes.add("wounds", wounds, category=CATEGORY)

    @property
    def blood_lost(self) -> float:
        """The share of its blood it has lost, 0 to 1."""
        return self.obj.attributes.get("blood_lost", default=0.0, category=CATEGORY)

    @blood_lost.setter
    def blood_lost(self, share: float) -> None:
        self.obj.attributes.add("blood_lost", min(1.0, max(0.0, share)), category=CATEGORY)

    @property
    def blood_grams(self) -> float:
        return BLOOD_PER_KG * getattr(self.obj, "default_weight", 60000) / 1000

    @property
    def is_bleeding(self) -> bool:
        return any(wound["bleeding"] >= BLEEDS_AT[0] for wound in self.wounds)

    @property
    def is_hurt(self) -> bool:
        return bool(self.wounds)

    def random_part(self) -> str:
        """A part of the body, the bigger the likelier."""
        parts = [part for part in self.obj.body.parts if part.area]
        return random.choices(parts, weights=[part.area for part in parts])[0].key

    def hurt(self, kind: str, severity: float, part: str | None = None) -> str | None:
        """Take a wound, or make one of the same kind there worse. Returns the part."""
        part = part or self.random_part()
        if not self.obj.body.has(part) or getattr(self.obj, "is_dead", False):
            return None
        shape = KINDS[kind]
        severity = min(1.0, max(0.01, severity))
        wounds = self.wounds
        wound = next((w for w in wounds if w["kind"] == kind and w["part"] == part), None)
        if wound is None:
            wound = {"kind": kind, "part": part, "severity": 0.0, "bleeding": 0.0, "dirt": 0.0, "infection": 0.0,
                     "bandaged": False, "splinted": False}
            wounds.append(wound)
        wound["severity"] = min(1.0, max(severity, wound["severity"] + severity / 2))
        wound["bleeding"] = wound["bleeding"] + shape.bleeds * severity**2
        wound["dirt"] = max(wound["dirt"], shape.dirt)
        wound["bandaged"] = False
        self._save(wounds)
        self.update_conditions()
        return part

    def change(self, kind: str, part: str, **values) -> None:
        wounds = self.wounds
        for wound in wounds:
            if wound["kind"] == kind and wound["part"] == part:
                wound.update(values)
        self._save(wounds)
        self.update_conditions()

    def bleed(self, wound: dict, hours: float) -> float:
        """Grams lost from a wound over `hours`, as it clots."""
        rate = wound["bleeding"] * (BANDAGED_BLEEDS if wound["bandaged"] else 1.0)
        half_life = KINDS[wound["kind"]].clots * (1 + 2 * wound["severity"])
        left = 0.5 ** (hours / half_life)
        wound["bleeding"] = wound["bleeding"] * left if wound["bleeding"] * left > 1 else 0.0
        return rate * hours * (1 + left) / 2

    def heal(self, wound: dict, hours: float) -> None:
        kind, obj = KINDS[wound["kind"]], self.obj
        if wound["infection"] >= INFECTION_AT[0]:
            return
        speed = REST_HEALS if obj.is_resting else 1.0
        if obj.hunger.share > 0.15:
            speed *= STARVED_HEALS
        if kind.bone and not wound["splinted"]:
            speed *= UNSPLINTED_HEALS
        wound["severity"] -= hours * speed / (24 * kind.heals_days)

    def fester(self, wound: dict, hours: float) -> None:
        """A dirty wound may get infected; an infection grows, the faster the graver the wound,
        and shrinks once it is clean. The body throws off that of a scratch by itself."""
        frailty = self.obj.illness.frailty
        if wound["infection"] <= 0:
            if random.random() < wound["dirt"] * min(1.0, wound["severity"] * 2) * hours / INFECTS_IN_HOURS * frailty:
                wound["infection"] = 0.05
            return
        growth = -BODY_FIGHTS
        if wound["dirt"] >= CLEAN_ENOUGH:
            growth += INFECTION_PER_DAY * frailty * min(1.0, 2 * wound["severity"])
        else:
            growth -= CLEAN_CLEARS
        if self.obj.is_resting:
            growth -= FIGHT_AT_REST
        wound["infection"] = min(1.0, max(0.0, wound["infection"] + growth * hours / 24))
        if wound["infection"] >= FEVER_FROM:
            self.obj.illness.catch(FEVER.key, peak=min(1.0, 0.4 + wound["infection"] / 2))

    def tick(self, hours: float) -> None:
        wounds = self.wounds
        if not wounds and not self.blood_lost:
            return
        lost = 0.0
        for wound in wounds:
            lost += self.bleed(wound, hours)
            self.fester(wound, hours)
            self.heal(wound, hours)
        self._save([wound for wound in wounds if wound["severity"] > 0])
        if lost:
            self.obj.thirst.increase(lost)
        self.blood_lost = self.blood_lost + lost / self.blood_grams - BLOOD_BACK_PER_DAY * hours / 24
        self.update_conditions()

    def update_conditions(self) -> None:
        """Make the conditions of each part match its wounds."""
        health = self.obj.health
        wounds = self.wounds
        wanted: dict[tuple[str, str | None], int] = {}
        for wound in wounds:
            part = wound["part"]
            wanted[(wound["kind"], part)] = stage_at(wound["severity"], STAGE_AT)
            flow = wound["bleeding"] * (BANDAGED_BLEEDS if wound["bandaged"] else 1.0)
            for key, stage in (("bleeding", stage_at(flow, BLEEDS_AT)), ("infection", stage_at(wound["infection"], (*INFECTION_AT, 1.0)))):
                if stage is not None:
                    wanted[(key, part)] = max(stage, wanted.get((key, part), 0))
        blood = stage_at(self.blood_lost, BLOOD_SHARES)
        if blood is not None:
            wanted[("blood loss", None)] = blood
        ours = {*KINDS, "bleeding", "infection", "blood loss"}
        for condition, _stage, part in health.active():
            if condition.key in ours and (condition.key, part) not in wanted:
                health.set_stage(condition.key, None, part)
        for (key, part), stage in wanted.items():
            health.set_stage(key, stage, part)

    def worst(self, part: str | None = None) -> dict | None:
        """The wound (on `part`) most in need of care: bleeding first, then infected or
        dirty ones, then unsplinted bones, then the gravest."""
        found = [wound for wound in self.wounds if part is None or wound["part"] == part]
        return max(found, key=urgency, default=None)

    def describe(self, looker) -> str:
        """What others see of its wounds."""
        seen = [wound for wound in self.wounds if wound["severity"] >= STAGE_AT[1] or wound["bleeding"] >= BLEEDS_AT[0]]
        if not seen:
            return ""
        name = self.obj.get_display_name(looker, command_narration=True)
        name = name[:1].upper() + name[1:]
        parts = " and ".join(dict.fromkeys(wound["part"] for wound in seen))
        verb = "is bleeding from the" if self.is_bleeding else "is hurt on the"
        return f"{name} {verb} {parts}."

    def reset(self) -> None:
        self._save([])
        self.blood_lost = 0.0


def needs(wound: dict) -> list[str]:
    """What still has to be done for a wound: clean, bandage, splint."""
    kind, found = KINDS[wound["kind"]], []
    if wound["dirt"] >= CLEAN_ENOUGH:
        found.append("clean")
    if not wound["bandaged"] and (kind.dirt or wound["bleeding"]):
        found.append("bandage")
    if kind.bone and not wound["splinted"]:
        found.append("splint")
    return found


def urgency(wound: dict) -> tuple:
    bleeding = 0.0 if wound["bandaged"] else wound["bleeding"]
    return (bleeding >= BLEEDS_AT[0], bool(needs(wound)), wound["infection"], wound["severity"])


class InjuryMixin:
    @lazy_property
    def injuries(self) -> InjuryHandler:
        return InjuryHandler(self)

    def get_display_desc(self, looker, **kwargs):
        desc = super().get_display_desc(looker, **kwargs)
        wounds = self.injuries.describe(looker) if looker != self else ""
        return f"{desc}\n{wounds}" if wounds else desc

    def at_body_parts_lost(self, parts) -> None:
        super().at_body_parts_lost(parts)
        lost = {part.key for part in parts}
        injuries = self.injuries
        injuries._save([wound for wound in injuries.wounds if wound["part"] not in lost])
        injuries.update_conditions()
