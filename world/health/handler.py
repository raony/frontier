"""The health handler: which conditions a creature suffers and what they do."""

from __future__ import annotations

import math

from evennia.utils.utils import lazy_property

from .conditions import ConditionType, Stage, get_condition

CATEGORY = "health"


class HealthHandler:
    """Active conditions, stored as [{"key", "part", "stage"}] on the creature."""

    def __init__(self, obj):
        self.obj = obj

    def _records(self) -> list[dict]:
        return list(self.obj.attributes.get("conditions", default=[], category=CATEGORY))

    def _save(self, records: list[dict]) -> None:
        self.obj.attributes.add("conditions", records, category=CATEGORY)

    def active(self) -> list[tuple[ConditionType, Stage, str | None]]:
        result = []
        for record in self._records():
            condition = get_condition(record["key"])
            result.append((condition, condition.stage(record["stage"], record.get("part")), record.get("part")))
        return result

    def stage_of(self, key: str, part: str | None = None) -> int | None:
        record = next((r for r in self._records() if r["key"] == key and r.get("part") == part), None)
        return record["stage"] if record else None

    def has(self, key: str, part: str | None = None) -> bool:
        return self.stage_of(key, part) is not None

    def set_stage(self, key: str, stage: int | None, part: str | None = None) -> None:
        """Move a condition to `stage` (None cures it), telling the sufferer what changed."""
        condition = get_condition(key)
        previous = self.stage_of(key, part)
        if previous == stage:
            return
        records = [r for r in self._records() if not (r["key"] == key and r.get("part") == part)]
        if stage is not None:
            records.append({"key": key, "part": part, "stage": stage})
        was_unconscious = self.has_effect("unconscious")
        self._save(records)

        if stage is None:
            message = condition.cured.format(part=part)
        elif previous is None or stage > previous:
            message = condition.stage(stage, part).onset
        else:
            message = condition.stage(stage, part).easing
        if message and not getattr(self.obj, "is_asleep", False):
            self.obj.msg(message)

        now_unconscious = self.has_effect("unconscious")
        if now_unconscious and not was_unconscious:
            self.obj.at_knocked_out(condition)
        elif was_unconscious and not now_unconscious:
            self.obj.at_come_to()

    def clear(self) -> None:
        self._save([])

    def effects(self, name: str) -> list:
        return [stage.effects[name] for _condition, stage, _part in self.active() if name in stage.effects]

    def has_effect(self, name: str) -> bool:
        return any(self.effects(name))

    def factor(self, name: str) -> float:
        """The product of an effect over every condition."""
        return math.prod(self.effects(name))

    @property
    def movement_factor(self) -> float:
        return self.factor("movement_factor")

    def labels(self) -> list[str]:
        return [stage.label for _condition, stage, _part in self.active() if stage.label]

    def tick(self, hours: float) -> None:
        """Apply what conditions do over time; lethal ones kill."""
        for _condition, stage, _part in self.active():
            for need, rate in stage.effects.get("per_hour", {}).items():
                handler = getattr(self.obj, need, None)
                if handler is not None:
                    handler.increase(rate * hours)
        lethal = next((condition for condition, stage, _part in self.active() if stage.effects.get("lethal")), None)
        if lethal and not getattr(self.obj, "is_dead", True):
            self.obj.die()


class HealthMixin:
    """Gives a creature a health handler and the hooks conditions call."""

    @lazy_property
    def health(self) -> HealthHandler:
        return HealthHandler(self)

    def at_knocked_out(self, condition: ConditionType) -> None:
        if hasattr(self, "start_resting"):
            self.start_resting()
        if hasattr(self, "update_awareness"):
            self.update_awareness()
        if self.location:
            self.location.msg_contents("$You() $conj(collapse) and $conj(lie) still.", from_obj=self, exclude=(self,))

    def at_come_to(self) -> None:
        if hasattr(self, "update_awareness"):
            self.update_awareness()
        self.msg("You come to.")
