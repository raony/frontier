"""Searching an area: for things lost to sight, and for what the land itself gives
(firewood, water: see `finds`)."""

from __future__ import annotations

import random

from evennia import AttributeProperty

from world.actions import ActionFailed
from world.actions.seek import Seek, skill_value

from . import proximity
from .finds import LandFind, land_find_for
from .noticing import has_noticed, notice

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
    skill = "searching"
    exertion = 0.6
    looking_for = AttributeProperty(default="")
    plan_attributes = ("until", "looking_for")

    def wants_more(self) -> bool:
        """Firewood is gathered for as long as you like; a thing found is found."""
        land = land_find_for(self.actor.location, self.looking_for)
        return land is not None and land.gathered

    @property
    def in_the_dark(self) -> bool:
        vision = getattr(self.actor, "vision", None)
        return vision is not None and not vision.can_see

    def ensure_possible(self) -> None:
        """Lost things need light; firewood and water can be felt for in the dark."""
        if self.in_the_dark and land_find_for(self.actor.location, self.looking_for) is None:
            raise ActionFailed("It's too dark to search.")

    def candidates(self) -> list:
        actor = self.actor
        location = actor.location
        if not proximity.uses_spots(location):
            return []
        wanted = self.looking_for.lower()
        hidden = []
        if not self.in_the_dark:
            hidden = [
                obj
                for obj in location.contents
                if obj != actor
                and not proximity.can_see(actor, obj)
                and (not wanted or wanted in obj.key.lower() or any(wanted in alias for alias in obj.aliases.all()))
            ]
            random.shuffle(hidden)
        land = land_find_for(location, wanted)
        if land is not None:
            if land.available():
                hidden.append(land)
            elif not hidden:
                raise ActionFailed(land.nothing_here)
        return hidden

    def chance(self, candidate) -> float:
        if isinstance(candidate, LandFind):
            return candidate.chance(self.actor, dark=self.in_the_dark)
        biome = getattr(self.actor.location, "biome", None)
        base = CLOSED_LAND_CHANCE if biome is not None and not biome.open_sight else OPEN_LAND_CHANCE
        elusive = 1 - getattr(candidate, "elusiveness", 0.0) / 2
        perception = getattr(self.actor, "perception", 1.0)
        return min(1.0, (base + SKILL_BONUS * skill_value(self.actor, "searching")) * elusive * perception)

    def at_step(self) -> float | None:
        actor, area = self.actor, self.actor.location
        if getattr(area, "feature", None) and not self.in_the_dark and not has_noticed(actor, area):
            notice(actor, area)
            actor.msg(f"You notice {area.feature}.")
        return super().at_step()

    def at_found(self, found) -> None:
        """A lost thing is searched out and you end up by it; a creature is only spotted
        again, still some way off."""
        actor = self.actor
        if isinstance(found, LandFind):
            found.found(actor)
            return
        if found.tags.has("living_being", category="living_state"):
            proximity.catch_sight_of(actor, found)
            name = found.get_display_name(actor, command_narration=True)
            actor.msg(f"You spot {name} again.")
            return
        proximity.approach(actor, found)
        actor.location.msg_contents("$You() $conj(find) $obj(found).", from_obj=actor, mapping={"found": found})
