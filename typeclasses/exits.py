"""
Exits

Exits are connectors between Rooms. An exit always has a destination property
set and has a single command defined on itself with the same name as its key,
for allowing Characters to traverse the exit to its destination.

"""

from evennia import AttributeProperty
from evennia.objects.objects import DefaultExit, ExitCommand

from world import gameclock
from world.actions import ActionFailed, Walk

from .objects import ObjectParent

EASY_COST = 2
HARD_COST = 6


def set_off(caller, exit_obj) -> bool:
    """Start walking (or riding) through `exit_obj`. Returns False, telling the caller
    why, if they can't."""
    try:
        caller.actions.start(Walk, exit_id=exit_obj.id)
    except ActionFailed as failed:
        caller.msg(str(failed))
        return False
    verb = "$conj(ride)" if getattr(caller, "mount", None) else "$conj(head)"
    caller.location.msg_contents(f"$You() {verb} off {exit_obj.key}.", from_obj=caller)
    caller.msg(f"It will take {gameclock.describe_span_and_real(caller.actions.current.party_seconds(exit_obj))}.")
    return True


class TimedExitCommand(ExitCommand):
    """Going through an exit that takes time starts walking; others are crossed at once."""

    def func(self):
        caller = self.caller
        exit_obj = self.obj
        actions = getattr(caller, "actions", None)
        if actions is None or not exit_obj.travel_seconds(caller) or not exit_obj.access(caller, "traverse"):
            return super().func()
        set_off(caller, exit_obj)


class Exit(ObjectParent, DefaultExit):
    """Base exit connecting two rooms, with the effort and time it takes to cross.

    `tiredness_cost` is the effort; `travel_seconds(mover)` the game time. Exits that
    take no time (doors, the way into a cave) are crossed at once; the others start a
    Walk action that moves the mover when the time is up.
    """

    exit_command = TimedExitCommand
    tiredness_cost = AttributeProperty(default=0)
    travel_minutes = AttributeProperty(default=0)

    @property
    def effort(self) -> float:
        """The tiredness of crossing as the ground is now."""
        return self.tiredness_cost or 0

    def travel_seconds(self, mover) -> float:
        """Game seconds `mover` takes to cross: `travel_minutes`, at the mover's pace."""
        minutes = self.travel_minutes or 0
        if minutes and hasattr(mover, "movement_time"):
            minutes = mover.movement_time(minutes)
        return minutes * 60

    def at_post_traverse(self, traversing_object, source_location, **kwargs):
        """Tire the traveller by `effort`, scaled by what it carries."""
        super().at_post_traverse(traversing_object, source_location, **kwargs)
        cost = self.effort
        if cost and hasattr(traversing_object, "tiredness"):
            if hasattr(traversing_object, "movement_cost"):
                cost = traversing_object.movement_cost(cost)
            traversing_object.tiredness.increase(cost)


class EasyExit(Exit):
    """Exit that requires little effort to traverse."""

    tiredness_cost = AttributeProperty(default=EASY_COST)


class HardExit(Exit):
    """Exit that requires a lot of effort to traverse."""

    tiredness_cost = AttributeProperty(default=HARD_COST)
