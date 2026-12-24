"""Seeking: looking around for something, the common ground of foraging,
searching for what was lost to sight and, later, hunting.

A seek takes `minutes` of game time and some effort. When the time is up it
looks over `candidates()`; each is found with `chance(candidate)`, which
subclasses work out from skill and the lie of the land. The first one found
goes to `at_found`; with none, the seeker is told `nothing_found`.
"""

from __future__ import annotations

from random import random

from .action import Action, RoundFailed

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
        if found is None:
            raise RoundFailed(self.nothing_found)
        self.at_found(found)
        return None
