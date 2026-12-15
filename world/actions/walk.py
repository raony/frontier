"""Walking through an exit that takes time: one step, the move at the end."""

from __future__ import annotations

from evennia import AttributeProperty, search_object

from .action import Action, ActionFailed


class Walk(Action):
    """Cross to where an exit leads. The exit says how long that takes (`travel_seconds`)
    and how tiring it is (`tiredness_cost`); the move itself happens when the time is up."""

    noun = "walking"
    exit_id = AttributeProperty(default=None)

    @property
    def exit(self):
        found = search_object(f"#{self.exit_id}") if self.exit_id else []
        return found[0] if found else None

    def progress_label(self) -> str:
        exit_obj = self.exit
        if exit_obj is None:
            return super().progress_label()
        verb = "Riding" if getattr(self.actor, "mount", None) else "Walking"
        return f"{verb} {exit_obj.key}"

    def at_begin(self) -> float:
        actor = self.actor
        if getattr(actor, "is_unconscious", False):
            raise ActionFailed("You are out cold.")
        exit_obj = self.exit
        if exit_obj is None or exit_obj.location != actor.location:
            raise ActionFailed("You can't go that way.")
        if getattr(actor, "is_resting", False):
            actor.stop_resting()
            actor.location.msg_contents("$You() $conj(stand) up.", from_obj=actor)
        seconds = exit_obj.travel_seconds(actor)
        if seconds == float("inf"):
            raise ActionFailed("You can't move.")
        return seconds

    def at_step(self) -> float | None:
        exit_obj = self.exit
        if exit_obj is None or exit_obj.location != self.actor.location:
            raise ActionFailed("You lose your way.")
        destination = exit_obj.destination
        self.traverse(exit_obj, destination)
        if self.actor.location != destination:
            raise ActionFailed("You can't go on.")
        return self.at_arrival()

    def at_arrival(self) -> float | None:
        """Called after each crossing; return game seconds until the next one, or None."""
        return None
