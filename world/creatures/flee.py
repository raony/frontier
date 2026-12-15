"""Running off: a frightened animal bolts and is very likely to be lost to sight."""

from __future__ import annotations

from world.actions import Action
from world.geography import proximity

FLEE_SECONDS = 60
FLEE_FACTOR = 4.0


class Flee(Action):
    noun = "fleeing"

    def at_begin(self) -> float:
        actor = self.actor
        if proximity.spot_of(actor) is not None:
            proximity.step_away(actor)
        actor.location.msg_contents(f"$You() $conj({actor.flee_verb}) away!", from_obj=actor)
        return FLEE_SECONDS

    def at_step(self) -> None:
        self.actor.slip_out_of_sight(FLEE_FACTOR)
        return None
