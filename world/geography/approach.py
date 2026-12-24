"""Coming up to someone or something in the same area takes a little time."""

from __future__ import annotations

from evennia import AttributeProperty, search_object

from world.actions import Action, ActionFailed
from world.utils import narrate

from . import proximity


class Approach(Action):
    noun = "approaching"
    exertion = 0.8
    minutes = proximity.APPROACH_MINUTES
    target_id = AttributeProperty(default=None)

    @property
    def target(self):
        found = search_object(f"#{self.target_id}") if self.target_id else []
        return found[0] if found else None

    def keeps_in_sight(self) -> tuple:
        return (self.target_id,)

    def progress_label(self) -> str:
        target = self.target
        return f"Approaching {target.get_display_name(self.actor, command_narration=True)}" if target else "Approaching"

    def reachable_target(self):
        actor, target = self.actor, self.target
        if target is None or proximity.on_the_ground(target).location != actor.location:
            raise ActionFailed("It isn't here any more.")
        if not target.access(actor, "view"):
            raise ActionFailed("You have lost sight of it.")
        return target

    def at_begin(self) -> float:
        target = self.reachable_target()
        if proximity.together(self.actor, target):
            raise ActionFailed(f"You are already by {target.get_display_name(self.actor, command_narration=True)}.")
        return self.minutes * 60

    def at_step(self) -> None:
        actor = self.actor
        target = self.reachable_target()
        if getattr(target, "wild", False) and target.notices_close(actor):
            target.flee()
            raise ActionFailed("You don't get close enough.")
        proximity.approach(actor, target)
        narrate(actor, "$You() $conj(come) up to $you(target).", target=target)
        return None
