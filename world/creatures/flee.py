"""Running off: a frightened animal bolts and is very likely to be lost to sight."""

from __future__ import annotations

import random

from world import gameclock
from world.actions import Action
from world.geography import proximity
from world.geography.lattice import step_name
from world.geography.worldmap import cell_biome

FLEE_SECONDS = 60
FLEE_FACTOR = 4.0
LEAVES_AREA = 0.5
LINGERS_HOURS = 2


class Flee(Action):
    noun = "fleeing"

    def at_begin(self) -> float:
        actor = self.actor
        if proximity.spot_of(actor) is not None:
            proximity.step_away(actor)
        actor.location.msg_contents(f"$You() $conj({actor.flee_verb}) away!", from_obj=actor)
        return FLEE_SECONDS

    def at_step(self) -> None:
        actor = self.actor
        if random.random() < LEAVES_AREA and self.run_to_next_area():
            return None
        actor.slip_out_of_sight(FLEE_FACTOR)
        return None

    def run_to_next_area(self) -> bool:
        """Off into a neighbouring area, where it can still be found for a while. Those
        who see it go know which way it went."""
        from world.geography.places import ensure_area

        actor, area = self.actor, self.actor.location
        cell = getattr(area, "cell", None)
        if cell is None or not actor.wild:
            return False
        cells = [other for other in cell.neighbors() if (biome := cell_biome(other)) is not None and biome.passable]
        if not cells:
            return False
        there = random.choice(cells)
        way = step_name(cell, there)
        for viewer in proximity.watchers(actor):
            if proximity.can_look(viewer) and proximity.can_see(viewer, actor):
                viewer.msg(f"The {actor.key} runs off to the {way}.")
        actor.stay_until = gameclock.now_seconds() + LINGERS_HOURS * 3600
        self.location_id = None
        actor.ndb.moving_for_action = True
        try:
            actor.move_to(ensure_area(there), quiet=True, move_type="unaware")
        finally:
            actor.ndb.moving_for_action = False
        return True
