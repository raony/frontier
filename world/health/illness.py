"""Illnesses: caught from bad food, foul water, wounds or cold, they run their course.

Catching one (`catch`) starts it off unnoticed; after a while it sets in, gets worse to its
peak and passes. How bad it gets is a matter of luck and of the state the body is in, and
lying down and staying fed and watered make it pass sooner. What it does at each stage is an
ordinary condition (`ConditionType`).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from evennia.utils.utils import lazy_property

from .conditions import ConditionType, Stage, register

CATEGORY = "illness"
REST_HEALS = 1.5
WORN_OUT_HEALS = 0.6
CHILL_RISK_PER_HOUR = 0.02
CHILLED_CORE = 36.0


@dataclass(frozen=True)
class Illness:
    """`stirs` hours pass before it sets in, `lasts` hours (at rest less) until it is over."""

    key: str
    stirs: tuple[float, float]
    lasts: tuple[float, float]
    vomits: float = 0.0


STOMACH = Illness("stomach sickness", stirs=(4, 16), lasts=(18, 60), vomits=0.35)
FEVER = Illness("fever", stirs=(12, 36), lasts=(48, 120))
ILLNESSES = {illness.key: illness for illness in (STOMACH, FEVER)}

register(
    ConditionType(
        key=STOMACH.key,
        name="stomach sickness",
        cured="Your stomach has settled.",
        stages=(
            Stage(
                "queasy",
                "Your stomach churns.",
                onset="Your stomach churns; something you ate or drank doesn't agree with you.",
                easing="Your stomach is still uneasy, but the worst is over.",
                effects={"per_hour": {"thirst": 40}, "abilities": {"endurance": 0.9}},
            ),
            Stage(
                "sick",
                "Cramps twist your gut and you can't keep anything down.",
                onset="Cramps twist your gut; you are sick.",
                easing="The cramps ease a little.",
                effects={
                    "per_hour": {"thirst": 120, "tiredness": 1.0},
                    "abilities": {"endurance": 0.65, "strength": 0.8, "agility": 0.85},
                    "nausea": True,
                },
            ),
            Stage(
                "very sick",
                "You are violently sick and too weak to stand for long.",
                onset="Your body empties itself again and again; you can hardly stand.",
                effects={
                    "per_hour": {"thirst": 220, "tiredness": 2.0},
                    "abilities": {"endurance": 0.4, "strength": 0.6, "agility": 0.6, "perception": 0.8},
                    "nausea": True,
                },
            ),
        ),
    )
)

register(
    ConditionType(
        key=FEVER.key,
        name="fever",
        cured="Your head is clear and the aches are gone.",
        stages=(
            Stage(
                "a cold",
                "Your nose runs and your throat is sore.",
                onset="Your throat is sore and your nose starts to run.",
                easing="The fever has broken; only a cough is left.",
                effects={"abilities": {"endurance": 0.9, "perception": 0.9}},
            ),
            Stage(
                "feverish",
                "You are hot and shivering at once, and every joint aches.",
                onset="You shiver, though your forehead burns; every joint aches.",
                easing="The fever eases a little.",
                effects={
                    "per_hour": {"thirst": 60, "tiredness": 1.5},
                    "abilities": {"endurance": 0.65, "strength": 0.8, "perception": 0.8},
                    "stupor": 4,
                },
            ),
            Stage(
                "high fever",
                "You burn with fever; things swim and won't keep still.",
                onset="Fever takes hold of you; the world sways and voices come from far off.",
                effects={
                    "per_hour": {"thirst": 120, "tiredness": 2.5},
                    "abilities": {"endurance": 0.4, "strength": 0.6, "perception": 0.6, "agility": 0.7},
                    "stupor": 10,
                },
            ),
        ),
    )
)


class IllnessHandler:
    """What a creature has caught, stored as {key: {"stirs", "hours", "length", "peak"}}:
    hours until it sets in, hours it has run, how long it runs, how bad it gets (0 to 1)."""

    def __init__(self, obj):
        self.obj = obj

    def _all(self) -> dict[str, dict]:
        stored = self.obj.attributes.get("caught", default={}, category=CATEGORY)
        return {key: dict(course) for key, course in stored.items()}

    def _save(self, caught: dict[str, dict]) -> None:
        self.obj.attributes.add("caught", caught, category=CATEGORY)

    @property
    def caught(self) -> list[str]:
        return list(self._all())

    @property
    def frailty(self) -> float:
        """How open to illness the body is: more when starved, parched or worn out."""
        obj = self.obj
        worn = sum(1 for need in ("hunger", "thirst") if getattr(obj, need).share > 0.15)
        worn += 1 if obj.tiredness.value > 60 else 0
        return (1 + 0.4 * worn) / max(0.4, getattr(obj, "endurance", 1.0)) ** 0.5

    def risk(self, key: str, chance: float) -> bool:
        """Something that might make it ill. True if it catches it."""
        if chance <= 0 or random.random() >= min(0.95, chance * self.frailty):
            return False
        return self.catch(key)

    def catch(self, key: str, peak: float | None = None) -> bool:
        caught = self._all()
        if key in caught:
            return False
        illness = ILLNESSES[key]
        if peak is None:
            peak = min(1.0, random.uniform(0.2, 0.9) * self.frailty)
        length = illness.lasts[0] + (illness.lasts[1] - illness.lasts[0]) * peak
        caught[key] = {"stirs": random.uniform(*illness.stirs), "hours": 0.0, "length": length, "peak": peak}
        self._save(caught)
        return True

    def cure(self, key: str) -> None:
        caught = self._all()
        if caught.pop(key, None) is not None:
            self._save(caught)
        self.obj.health.set_stage(key, None)

    def ease(self, key: str, hours: float) -> bool:
        """Something that helps: its course jumps `hours` ahead once past its worst, and it
        gets less bad before that."""
        caught = self._all()
        course = caught.get(key)
        if course is None:
            return False
        course["peak"] *= 0.85
        if course["hours"] > course["length"] / 2:
            course["hours"] += hours
        self._save(caught)
        return True

    def tick(self, hours: float) -> None:
        caught = self._all()
        if not caught:
            return
        for key, course in list(caught.items()):
            if course["stirs"] > 0:
                course["stirs"] -= hours
                continue
            course["hours"] += hours * self.pace()
            if course["hours"] >= course["length"]:
                del caught[key]
                self.obj.health.set_stage(key, None)
                continue
            badness = course["peak"] * math.sin(math.pi * course["hours"] / course["length"])
            stage = 2 if badness > 0.75 else 1 if badness > 0.4 else 0
            self.obj.health.set_stage(key, stage)
            if ILLNESSES[key].vomits and stage and random.random() < ILLNESSES[key].vomits * hours * stage:
                self.throw_up()
        self._save(caught)

    def pace(self) -> float:
        """How fast an illness runs its course: quicker lying down, slower worn out."""
        obj = self.obj
        pace = REST_HEALS if obj.is_resting else 1.0
        if obj.hunger.share > 0.15 or obj.thirst.share > 0.3:
            pace *= WORN_OUT_HEALS
        return pace

    def throw_up(self) -> None:
        obj = self.obj
        if obj.hunger.gut + obj.thirst.gut <= 0 or obj.is_dead:
            return
        obj.hunger.gut = obj.hunger.gut / 3
        obj.thirst.gut = obj.thirst.gut / 3
        if obj.location and getattr(obj, "is_aware", True):
            obj.location.msg_contents("$You() $conj(throw) up.", from_obj=obj)

    def reset(self) -> None:
        self._save({})


def feel_the_cold(creature, hours: float) -> None:
    """A long chill, worse when wet, brings on a cold or a fever."""
    if creature.thermal.core >= CHILLED_CORE and creature.wet.level < 2:
        return
    if creature.thermal.feeling not in ("chilly", "cold", "freezing"):
        return
    risk = CHILL_RISK_PER_HOUR * hours * (2 if creature.wet.level >= 2 else 1)
    creature.illness.risk(FEVER.key, risk)


class IllnessMixin:
    @lazy_property
    def illness(self) -> IllnessHandler:
        return IllnessHandler(self)
