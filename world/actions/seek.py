"""Seeking: looking around for something, the common ground of foraging,
searching for what was lost to sight and, later, hunting.

A seek takes `minutes` of game time and some effort. When the time is up it
looks over `candidates()`; each is found with `chance(candidate)`, which
subclasses work out from skill and the lie of the land. The first one found
goes to `at_found`; with none, the seeker is told `nothing_found`.

Given `until` (absolute game seconds) a seek is a stint of work: it searches
again and again until that time, and finding nothing doesn't end it.
"""

from __future__ import annotations

from random import random

from evennia import AttributeProperty

from world import gameclock

from .action import Action, ActionFailed

SKILL_VALUES = {"untrained": 0, "novice": 1, "journeyman": 2, "master": 3}


def skill_value(creature, skill_key: str) -> int:
    """0 (untrained) to 3 (master)."""
    label = creature.get_skill_level_label(skill_key) if hasattr(creature, "get_skill_level_label") else "untrained"
    return SKILL_VALUES.get((label or "untrained").lower(), 0)


class Seek(Action):
    """Base class: set `noun`, `minutes`, `effort`, `nothing_found`; implement `candidates`,
    `chance` and `at_found`; `ensure_possible` refuses to start (or finish) when it can't be done."""

    noun = "searching"
    minutes = 10
    effort = 2.0
    nothing_found = "You search around but find nothing."
    until = AttributeProperty(default=None)

    @property
    def on_stint(self) -> bool:
        return self.until is not None

    def time_left(self) -> float:
        return self.until - gameclock.now_seconds() if self.on_stint else 0.0

    def ensure_possible(self) -> None:
        """Raise ActionFailed if the seeker can't do this now."""

    def candidates(self) -> list:
        return []

    def chance(self, candidate) -> float:
        return 0.0

    def at_found(self, found) -> None:
        raise NotImplementedError

    def at_begin(self) -> float:
        self.ensure_possible()
        return self.minutes * 60

    def at_step(self) -> float | None:
        actor = self.actor
        if self.effort and hasattr(actor, "tiredness"):
            actor.tiredness.increase(self.effort)
        self.ensure_possible()
        found = next((candidate for candidate in self.candidates() if random() < self.chance(candidate)), None)
        if found is not None:
            self.at_found(found)
        elif self.on_stint:
            actor.msg(self.nothing_found)
        else:
            raise ActionFailed(self.nothing_found)
        if not self.on_stint:
            return None
        if self.time_left() >= self.minutes * 60:
            return self.minutes * 60
        if actor.location:
            actor.location.msg_contents(f"$You() $conj(finish) {self.noun}.", from_obj=actor)
        return None
