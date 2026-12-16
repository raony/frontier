"""Searching an area for things lost to sight."""

from __future__ import annotations

import random

from evennia import AttributeProperty

from world.actions import ActionFailed
from world.actions.seek import Seek, skill_value

from . import proximity

SEARCH_MINUTES = 10
OPEN_LAND_CHANCE = 0.5
CLOSED_LAND_CHANCE = 0.25
SKILL_BONUS = 0.1


class Search(Seek):
    """Comb the area for something out of sight: a dropped knife, a thrown stick.
    Open land makes it easier than forest; the `searching` skill helps."""

    noun = "searching"
    minutes = SEARCH_MINUTES
    effort = 1.0
    looking_for = AttributeProperty(default="")

    def ensure_possible(self) -> None:
        vision = getattr(self.actor, "vision", None)
        if vision is not None and not vision.can_see:
            raise ActionFailed("It's too dark to search.")

    def candidates(self) -> list:
        actor = self.actor
        location = actor.location
        if not proximity.uses_spots(location):
            return []
        wanted = self.looking_for.lower()
        hidden = [
            obj
            for obj in location.contents
            if obj != actor
            and not proximity.can_see(actor, obj)
            and (not wanted or wanted in obj.key.lower() or any(wanted in alias for alias in obj.aliases.all()))
        ]
        random.shuffle(hidden)
        return hidden

    def chance(self, candidate) -> float:
        biome = getattr(self.actor.location, "biome", None)
        base = CLOSED_LAND_CHANCE if biome is not None and not biome.open_sight else OPEN_LAND_CHANCE
        elusive = 1 - getattr(candidate, "elusiveness", 0.0) / 2
        perception = getattr(self.actor, "perception", 1.0)
        return min(1.0, (base + SKILL_BONUS * skill_value(self.actor, "searching")) * elusive * perception)

    def at_found(self, found) -> None:
        """A lost thing is searched out and you end up by it; a creature is only spotted
        again, still some way off."""
        actor = self.actor
        if found.tags.has("living_being", category="living_state"):
            proximity.catch_sight_of(actor, found)
            name = found.get_display_name(actor, command_narration=True)
            return actor.msg(f"You spot {name} again.")
        proximity.approach(actor, found)
        actor.location.msg_contents("$You() $conj(find) $obj(found).", from_obj=actor, mapping={"found": found})
