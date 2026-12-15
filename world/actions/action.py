"""Actions: things a creature does over game time, one at a time.

An action is a persistent Script stored on its actor under the key "action",
so it survives a server reload and there is never more than one. It runs in
steps: `at_begin` checks it can start and returns the game seconds until the
first step; each `at_step` does the work and returns the game seconds until the
next step, or None when the action is done. Foraging is one step; a journey is
one step per mile.

Starting another action, walking off on your own, lying down to rest, passing
out or dying interrupts the current one. Durations are in game seconds and
follow the game clock (TIME_FACTOR); TIME_SCALE speeds everything up in tests.
"""

from __future__ import annotations

from django.conf import settings
from evennia import AttributeProperty, DefaultScript
from evennia.utils.utils import lazy_property

from world.utils import null_func

ACTION_KEY = "action"
TIME_SCALE = 1.0


class ActionFailed(Exception):
    """The action can't start or go on; the message tells the actor why."""


def real_seconds(game_seconds: float) -> int:
    """Whole real seconds (at least one) that `game_seconds` of game time take."""
    return max(1, round(game_seconds / settings.TIME_FACTOR * TIME_SCALE))


class Action(DefaultScript):
    """Base class for timed actions. Subclasses set `noun` and implement the hooks."""

    noun = "what you are doing"
    strenuous = True
    location_id = AttributeProperty(default=None)

    def at_script_creation(self):
        self.key = ACTION_KEY
        self.desc = self.noun
        self.persistent = True
        self.start_delay = True
        self.repeats = 0

    @property
    def actor(self):
        return self.obj

    def at_begin(self) -> float:
        """Check the action can start; return game seconds until the first step. Raise ActionFailed."""
        raise NotImplementedError

    def at_step(self) -> float | None:
        """Do one step of work; return game seconds until the next step, or None when done."""
        raise NotImplementedError

    def at_interrupt(self) -> None:
        """Called when the action is cut short."""

    def wait(self, game_seconds: float) -> None:
        location = self.actor.location
        self.location_id = location.id if location else None
        seconds = real_seconds(game_seconds)
        self.stop()
        self.start(interval=seconds, start_delay=seconds, repeats=0)

    def can_go_on(self) -> bool:
        actor = self.actor
        location = actor.location
        if location is None or location.id != self.location_id:
            return False
        return not any(getattr(actor, state, False) for state in ("is_dead", "is_unconscious", "is_resting"))

    def at_repeat(self):
        if not self.can_go_on():
            return self.interrupt()
        try:
            seconds = self.at_step()
        except ActionFailed as failed:
            self.actor.msg(str(failed))
            return self.delete()
        if self.pk is None:
            return
        if seconds is None:
            return self.delete()
        self.wait(seconds)

    def interrupt(self, narrate: bool = True) -> None:
        self.at_interrupt()
        actor = self.actor
        if narrate and actor.location and not getattr(actor, "is_dead", False):
            actor.location.msg_contents(f"$You() $conj(stop) {self.noun}.", from_obj=actor)
        self.delete()

    def traverse(self, exit_obj, destination) -> None:
        """Walk through an exit as part of this action, without interrupting it."""
        actor = self.actor
        actor.ndb.moving_for_action = True
        try:
            exit_obj.at_traverse(actor, destination)
        finally:
            actor.ndb.moving_for_action = False
        if self.pk is not None and actor.location:
            self.location_id = actor.location.id


class ActionHandler:
    """The one action a creature is busy with, if any. Keeps no state of its own."""

    def __init__(self, obj):
        self.obj = obj

    @property
    def current(self) -> Action | None:
        found = self.obj.scripts.get(ACTION_KEY)
        return found[0] if found else None

    @property
    def busy(self) -> bool:
        return self.current is not None

    def start(self, action_class, **attributes) -> Action:
        """Begin a new action, interrupting the current one. Raises ActionFailed."""
        self.interrupt()
        action = self.obj.scripts.add(action_class, autostart=False)
        for name, value in attributes.items():
            setattr(action, name, value)
        try:
            seconds = action.at_begin()
        except ActionFailed:
            action.delete()
            raise
        action.wait(seconds)
        return action

    def interrupt(self, narrate: bool = True) -> bool:
        action = self.current
        if action is None:
            return False
        action.interrupt(narrate=narrate)
        return True


class ActorMixin:
    """Lets a creature carry out timed actions and stops them when it does something else."""

    @lazy_property
    def actions(self) -> ActionHandler:
        return ActionHandler(self)

    @property
    def is_active(self) -> bool:
        """Walked somewhere since the last metabolism tick, or busy with strenuous work."""
        action = self.actions.current
        if action is not None and action.strenuous:
            return True
        return getattr(super(), "is_active", False)

    def start_resting(self):
        self.actions.interrupt()
        getattr(super(), "start_resting", null_func)()

    def die(self):
        self.actions.interrupt(narrate=False)
        getattr(super(), "die", null_func)()

    def at_post_move(self, source_location, move_type="move", **kwargs):
        super().at_post_move(source_location, move_type=move_type, **kwargs)
        if not self.ndb.moving_for_action:
            self.actions.interrupt()
