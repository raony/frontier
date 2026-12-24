"""Snares: loops of cord on the runs of small game, set and checked later.

What a snare has caught is worked out when someone checks it, from the hours it has
stood: each hour is a chance of HOURLY_CHANCE x the region's small game, better with the
hunting skill of whoever set it. Snares crowded into one area share its game.
"""

from __future__ import annotations

import random

from evennia import AttributeProperty, create_object, search_object

from typeclasses.objects import Item
from world import gameclock
from world.actions import Action, ActionFailed
from world.actions.seek import practise, skill_value
from world.geography import proximity
from world.geography.lattice import region_of
from world.utils import narrate

from . import wildlife
from .hunting import SKILL, make_carcass

SET_MINUTES = 15
HOURLY_CHANCE = 0.012
CATEGORY = "snare"


class Snare(Item):
    """A noose of cord. `set_at` is the game time it was last set or checked, None if not set."""

    default_weight = 50
    default_volume = 50
    set_at = AttributeProperty(default=None, category=CATEGORY)
    setter_skill = AttributeProperty(default=0.0, category=CATEGORY)

    @property
    def is_set(self) -> bool:
        return self.set_at is not None

    def get_display_states(self, looker, **kwargs) -> list[str]:
        return [*(["set"] if self.is_set else []), *super().get_display_states(looker, **kwargs)]

    def at_post_move(self, source_location, move_type="move", **kwargs):
        super().at_post_move(source_location, move_type=move_type, **kwargs)
        self.set_at = None


def snares_in(area) -> list[Snare]:
    return [obj for obj in area.contents if isinstance(obj, Snare) and obj.is_set]


def species_for(area) -> list[str]:
    biome = getattr(area, "biome", None)
    return list(biome.small_game) if biome else []


def catch_chance(snare: Snare, hours: float) -> float:
    area = snare.location
    small, _big = wildlife.region_game(region_of(area.cell))
    hourly = HOURLY_CHANCE * small * (1 + 0.5 * snare.setter_skill) / max(1, len(snares_in(area))) ** 0.5
    return 1 - (1 - min(1.0, hourly)) ** max(0.0, hours)


def check(snare: Snare):
    """Work out what happened to a set snare since it was last seen to. Returns the carcass
    it holds, if any; the snare is set again."""
    now = gameclock.now_seconds()
    hours = (now - snare.set_at) / 3600
    chance = catch_chance(snare, hours)
    snare.set_at = now
    if random.random() >= chance:
        return None
    area = snare.location
    species = random.choice(species_for(area))
    animal = create_object(wildlife.GAME[species], key=species, location=None)
    animal.move_to(area, quiet=True, move_type="unaware")
    wildlife.take_game(region_of(area.cell), wildlife.SMALL)
    carcass = make_carcass(animal)
    proximity.join([carcass], snare)
    return carcass


class SetSnare(Action):
    """Find a run and hang a snare over it."""

    noun = "setting a snare"
    exertion = 0.3
    snare_id = AttributeProperty(default=None)

    def carried_snare(self) -> Snare:
        found = search_object(f"#{self.snare_id}")
        if not found or proximity.on_the_ground(found[0]) != self.actor:
            raise ActionFailed("You don't have that snare any more.")
        return found[0]

    def at_begin(self) -> float:
        self.carried_snare()
        area = self.actor.location
        if getattr(area, "cell", None) is None or not species_for(area):
            raise ActionFailed("No small game runs here.")
        return SET_MINUTES * 60

    def at_step(self) -> None:
        actor, snare = self.actor, self.carried_snare()
        practise(actor, SKILL, SET_MINUTES)
        snare.move_to(actor.location, quiet=True, move_type="drop")
        snare.setter_skill = skill_value(actor, SKILL)
        snare.set_at = gameclock.now_seconds()
        narrate(actor, "$You() $conj(set) $you(snare).", snare=snare)
        return None
