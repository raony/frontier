"""Walking through an exit that takes time: one step, the move at the end."""

from __future__ import annotations

from evennia import AttributeProperty, search_object

from world.geography.pace import pace_of

from .action import Action, ActionFailed


LEVEL_GROUND = 6.0
RIDING_EXERTION = 0.3
MOST_LOAD = 2.0


class Walk(Action):
    """Cross to where an exit leads. The exit says how long that takes (`travel_seconds`)
    and how tiring it is (`tiredness_cost`); the move itself happens when the time is up."""

    noun = "walking"
    exit_id = AttributeProperty(default=None)

    @property
    def exit(self):
        found = search_object(f"#{self.exit_id}") if self.exit_id else []
        return found[0] if found else None

    @property
    def exertion(self) -> float:
        """Walking burns more over hard ground and under a load, riding far less."""
        exit_obj, actor = self.exit, self.actor
        minutes = getattr(exit_obj, "travel_minutes", 0) or 0
        cost = getattr(exit_obj, "tiredness_cost", 0) or 0
        ground = cost * 60 / minutes / LEVEL_GROUND if minutes and cost else 1.0
        ground *= pace_of(actor).exertion
        if getattr(actor, "mount", None):
            return ground * RIDING_EXERTION
        burden = getattr(actor, "burden", None)
        return ground * (min(MOST_LOAD, burden.movement_factor) if burden is not None else 1.0)

    @property
    def concealment(self) -> float:
        return pace_of(self.actor).concealment

    def progress_label(self) -> str:
        exit_obj = self.exit
        if exit_obj is None:
            return super().progress_label()
        verb = "Riding" if getattr(self.actor, "mount", None) else "Walking"
        return f"{verb} {exit_obj.key}"

    def at_begin(self) -> float:
        actor = self.actor
        exit_obj = self.exit
        if exit_obj is None or exit_obj.location != actor.location:
            raise ActionFailed("You can't go that way.")
        seconds = self.party_seconds(exit_obj)
        if seconds == float("inf"):
            raise ActionFailed("You can't move.")
        return seconds

    def party_seconds(self, exit_obj) -> float:
        """As long as the slowest of those who go along takes."""
        actor = self.actor
        followers = actor.followers_in(actor.location) if hasattr(actor, "followers_in") else []
        rider_apart = [obj for obj in followers if obj != getattr(actor, "mount", None)]
        return max(exit_obj.travel_seconds(walker) for walker in (actor, *rider_apart))

    def at_step(self) -> float | None:
        from world.health.accidents import may_fall

        exit_obj = self.exit
        if exit_obj is None or exit_obj.location != self.actor.location:
            raise ActionFailed("You lose your way.")
        destination = exit_obj.destination
        self.traverse(exit_obj, destination)
        if self.actor.location != destination:
            raise ActionFailed("You can't go on.")
        fell = may_fall(self.actor, destination)
        following = self.at_arrival()
        if fell and following is not None:
            self.at_fall()
            raise ActionFailed("You stop to see how badly you are hurt.")
        return following

    def at_fall(self) -> None:
        """Called when a fall cuts it short."""

    def at_arrival(self) -> float | None:
        """Called after each crossing; return game seconds until the next one, or None."""
        return None
