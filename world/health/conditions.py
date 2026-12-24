"""Condition types: what can be wrong with a body, stage by stage.

There are no hit points. A creature carries a set of conditions, each on the
whole body or on one body part, each with its own stages, consequences and
ways to get better. Condition types are data: register new ones here or in
the system that causes them (see world/temperature/conditions.py).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace

BODY = "body"
PART = "part"


@dataclass(frozen=True)
class Stage:
    """One stage of a condition.

    `label` is what the sufferer feels (shown by status). `onset` is told to the
    sufferer when the condition reaches this stage from a milder one, `easing`
    when it falls back to it from a worse one. `effects` are read by the
    systems they concern:

    - per_hour: {"tiredness": 1.0, "hunger": 100, "thirst": 400} added each game hour,
      in each need's units (kcal, grams of water)
    - movement_factor: multiplier on the effort of moving
    - slowness: multiplier on the time it takes
    - grip: multiplier on what the hands can hold
    - abilities: {"endurance": 0.8, "agility": 0.6} multipliers on abilities
    - stupor: hours of sleep owed it feels like when trying to wake (see world.living.waking)
    - unconscious: True knocks the creature out
    - lethal: True kills
    """

    key: str
    label: str
    onset: str = ""
    easing: str = ""
    effects: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ConditionType:
    key: str
    name: str
    stages: tuple[Stage, ...]
    scope: str = BODY
    cured: str = ""
    by_part: Callable[[str, int], dict] | None = None

    def stage(self, index: int, part: str | None = None) -> Stage:
        """A stage, on a body part: its texts name the part ({part}), and `by_part` adds
        what a condition there does."""
        stage = self.stages[index]
        if part is None:
            return stage
        return replace(
            stage,
            label=stage.label.format(part=part),
            onset=stage.onset.format(part=part),
            easing=stage.easing.format(part=part),
            effects={**stage.effects, **(self.by_part(part, index) if self.by_part else {})},
        )


CONDITIONS: dict[str, ConditionType] = {}


def register(condition: ConditionType) -> ConditionType:
    CONDITIONS[condition.key] = condition
    return condition


def get_condition(key: str) -> ConditionType:
    try:
        return CONDITIONS[key]
    except KeyError:
        raise ValueError(f"Unknown condition '{key}'.") from None
