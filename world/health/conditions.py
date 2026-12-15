"""Condition types: what can be wrong with a body, stage by stage.

There are no hit points. A creature carries a set of conditions, each on the
whole body or on one body part, each with its own stages, consequences and
ways to get better. Condition types are data: register new ones here or in
the system that causes them (see world/temperature/conditions.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field

BODY = "body"
PART = "part"


@dataclass(frozen=True)
class Stage:
    """One stage of a condition.

    `label` is what the sufferer feels (shown by status). `onset` is told to the
    sufferer when the condition reaches this stage from a milder one, `easing`
    when it falls back to it from a worse one. `effects` are read by the
    systems they concern:

    - per_hour: {"tiredness": 1.0, "hunger": 0.5, "thirst": 2.0} added each game hour
    - movement_factor: multiplier on the effort of moving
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

    def stage(self, index: int) -> Stage:
        return self.stages[index]


CONDITIONS: dict[str, ConditionType] = {}


def register(condition: ConditionType) -> ConditionType:
    CONDITIONS[condition.key] = condition
    return condition


def get_condition(key: str) -> ConditionType:
    try:
        return CONDITIONS[key]
    except KeyError:
        raise ValueError(f"Unknown condition '{key}'.") from None
