"""Seeking: looking around for something, the common ground of foraging,
searching for what was lost to sight and, later, hunting.

A seek takes `minutes` of game time and some effort. When the time is up it
looks over `candidates()`; each is found with `chance(candidate)`, which
subclasses work out from skill and the lie of the land. The first one found
goes to `at_found`, which may return the game seconds of a further step; with none, the seeker is told `nothing_found`.
"""

from __future__ import annotations

from random import random

from .action import Action, RoundFailed


def skill_value(creature, skill_key: str) -> float:
    """0 (untrained) to 3 (master)."""
    return creature.get_skill_value(skill_key) if hasattr(creature, "get_skill_value") else 0.0


def practise(creature, skill_key: str, minutes: float) -> None:
    """Working at a skill teaches it, and looking hard at things sharpens the eye."""
    if skill_key and hasattr(creature, "practise"):
        creature.practise(skill_key, minutes / 60)
    if hasattr(creature, "abilities"):
        creature.abilities.train("perception", minutes / 60)


class Seek(Action):
    """Base class: set `noun`, `minutes`, `effort`, `skill`, `nothing_found`; implement `candidates`,
    `chance` and `at_found`; `ensure_possible` refuses to start (or finish) when it can't be done."""

    noun = "searching"
    minutes = 10
    effort = 2.0
    skill = ""
    nothing_found = "You search around but find nothing."

    def ensure_possible(self) -> None:
        """Raise ActionFailed if the seeker can't do this now."""

    def candidates(self) -> list:
        return []

    def chance(self, candidate) -> float:
        return 0.0

    def at_found(self, found) -> float | None:
        raise NotImplementedError

    def at_begin(self) -> float:
        self.ensure_possible()
        return self.minutes * 60

    def at_step(self) -> float | None:
        actor = self.actor
        if self.effort and hasattr(actor, "tiredness"):
            actor.tiredness.increase(self.effort)
        self.ensure_possible()
        practise(actor, self.skill, self.minutes)
        found = next((candidate for candidate in self.candidates() if random() < self.chance(candidate)), None)
        if found is None:
            raise RoundFailed(self.nothing_found)
        return self.at_found(found)
