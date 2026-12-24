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

While a step is under way the script ticks up to BAR_WIDTH times and sends the
actor a progress bar as their prompt (`....X.......`), so clients that keep the
prompt in place show it moving.

Between steps of strenuous work a creature that has grown tired (BREAK_TIRED)
sits down for a break, BREAK_MINUTES at a time, until it is rested (RESTED_BELOW)
or stands up on its own, then goes on with the work.

Work that goes on after nightfall stops for a sleep too, once the creature is drowsy,
and at any hour once it is really sleepy; it goes on after waking. Something that has
to be seen to first (fetching water) can put a stint aside with `plan()` and hand it on
as its own `resume`, taken up again when it is done.

Any action can be kept up for a while: given `until` (absolute game seconds) it is a
stint, and each time it is done it begins another round (`at_begin` again) as long as
one still fits in the time left. A round that comes to nothing (`RoundFailed`) doesn't
end a stint, any other `ActionFailed` does; `wants_more` lets an action stop early.
"""

from __future__ import annotations

from contextlib import contextmanager

from django.conf import settings
from evennia import AttributeProperty, DefaultScript
from evennia.utils import delay
from evennia.utils.utils import class_from_module, lazy_property

from world import gameclock
from world.living import waking
from world.utils import null_func

ACTION_KEY = "action"
TIME_SCALE = 1.0
BAR_WIDTH = 12
BREAK_TIRED = 25
SLEEP_AT_NIGHT = 16
SLEEP_ANY_TIME = 24
RESTED_BELOW = 10
BREAK_MINUTES = 10
ROUND_SLACK = 60


class ActionFailed(Exception):
    """The action can't start or go on; the message tells the actor why."""


class RoundFailed(ActionFailed):
    """This round came to nothing, though another might not: a stint goes on."""


def real_seconds(game_seconds: float) -> int:
    """Whole real seconds (at least one) that `game_seconds` of game time take."""
    return max(1, round(game_seconds / settings.TIME_FACTOR * TIME_SCALE))


class Action(DefaultScript):
    """Base class for timed actions. Subclasses set `noun` and implement the hooks.

    `exertion` is how hard the work is on the body next to walking over open plains: it
    sets the food, water and warmth it burns (see `ActorMixin.exertion`). `concealment` is
    how much the actor stands out meanwhile, 1.0 being not hiding at all."""

    noun = "what you are doing"
    strenuous = True
    exertion = 1.0
    concealment = 1.0
    location_id = AttributeProperty(default=None)
    step_ticks = AttributeProperty(default=1)
    tick = AttributeProperty(default=0)
    on_break = AttributeProperty(default=False)
    resume_seconds = AttributeProperty(default=0.0)
    until = AttributeProperty(default=None)
    sleeping = AttributeProperty(default=False)
    resume = AttributeProperty(default=None)
    plan_attributes: tuple[str, ...] = ("until",)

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

    @property
    def on_stint(self) -> bool:
        """Kept up for a while, round after round."""
        return self.until is not None

    def time_left(self) -> float:
        return self.until - gameclock.now_seconds() if self.on_stint else 0.0

    def fits(self, seconds: float) -> bool:
        """Whether a round of `seconds` still fits in the stint, give or take a minute."""
        return self.time_left() >= seconds - ROUND_SLACK

    def wants_more(self) -> bool:
        """On a stint, whether to begin another round after one that went well."""
        return True

    def next_round(self) -> float | None:
        """Game seconds of another round if it fits in the time left, else None."""
        seconds = self.at_begin()
        if self.fits(seconds):
            return seconds
        actor = self.actor
        if actor.location:
            actor.location.msg_contents(f"$You() $conj(finish) {self.noun}.", from_obj=actor)
        return None

    def do_step(self) -> float | None:
        """A step, and on a stint the round after it when it was the last one."""
        try:
            seconds = self.at_step()
            if seconds is not None or self.pk is None or not self.on_stint or not self.wants_more():
                return seconds
        except RoundFailed as failed:
            if not self.on_stint:
                raise
            self.actor.msg(str(failed))
        return self.next_round()

    def plan(self) -> dict:
        """What it takes to start this action again later (see `ActionHandler.resume`)."""
        return {
            "action": f"{type(self).__module__}.{type(self).__qualname__}",
            "attributes": {name: getattr(self, name) for name in self.plan_attributes},
        }

    def finish(self) -> None:
        """Done; take up what was put aside for this, if anything."""
        actor, plan = self.actor, self.resume
        self.delete()
        if plan:
            actor.actions.resume(plan)

    def at_interrupt(self) -> None:
        """Called when the action is cut short."""

    def keeps_in_sight(self) -> tuple:
        """Ids of things the actor still keeps an eye on while busy with this."""
        return ()

    def progress_label(self) -> str:
        """What the progress prompt says the actor is doing."""
        return self.noun.capitalize()

    def prompt_label(self) -> str:
        if self.on_break:
            return "Sleeping" if self.sleeping else "Resting"
        return self.progress_label()

    def progress_bar(self) -> str:
        position = round(self.tick / self.step_ticks * (BAR_WIDTH - 1)) if self.step_ticks else 0
        return "." * position + "X" + "." * (BAR_WIDTH - 1 - position)

    def show_progress(self) -> None:
        self.actor.msg(prompt=f"{self.prompt_label()} {self.progress_bar()}")

    def wait(self, game_seconds: float) -> None:
        """Take `game_seconds` until the next step, ticking the progress bar on the way."""
        location = self.actor.location
        self.location_id = location.id if location else None
        total = real_seconds(game_seconds)
        self.step_ticks = max(1, min(BAR_WIDTH, total))
        self.tick = 0
        interval = max(1, round(total / self.step_ticks))
        self.stop()
        self.start(interval=interval, start_delay=interval, repeats=0)

    def can_go_on(self) -> bool:
        actor = self.actor
        location = actor.location
        if location is None or location.id != self.location_id:
            return False
        states = ["is_dead", "is_unconscious"]
        if not self.on_break:
            states.append("is_resting")
        elif not self.sleeping:
            states.append("is_asleep")
        return not any(getattr(actor, state, False) for state in states)

    def finish_step(self) -> None:
        """Run the remaining ticks of the current step at once (tests, builders)."""
        for _ in range(self.step_ticks - self.tick):
            if self.pk is None:
                return
            self.at_repeat()

    def at_repeat(self):
        if not self.can_go_on():
            return self.interrupt()
        self.tick += 1
        if self.tick < self.step_ticks:
            return self.show_progress()
        if self.on_break:
            return self.after_break_spell()
        try:
            seconds = self.do_step()
        except ActionFailed as failed:
            self.actor.msg(str(failed))
            return self.delete()
        if self.pk is None:
            return
        if seconds is None:
            return self.finish()
        if self.needs_sleep():
            return self.take_sleep(seconds)
        if self.needs_break():
            return self.take_break(seconds)
        self.wait(seconds)

    def needs_break(self) -> bool:
        tiredness = getattr(self.actor, "tiredness", None)
        return self.strenuous and tiredness is not None and tiredness.value >= BREAK_TIRED

    def needs_sleep(self) -> bool:
        from world.living.metabolism import is_night

        sleep = getattr(self.actor, "sleep", None)
        return sleep is not None and sleep.value >= (SLEEP_AT_NIGHT if is_night() else SLEEP_ANY_TIME)

    def take_sleep(self, resume_seconds: float) -> None:
        """Lie down for the night; the work goes on after waking."""
        actor = self.actor
        self.on_break = True
        self.sleeping = True
        self.resume_seconds = resume_seconds
        if actor.location:
            actor.location.msg_contents(f"$You() $conj(stop) {self.noun} to sleep.", from_obj=actor)
        with resting_for_action(actor):
            actor.fall_asleep()
        self.wait(BREAK_MINUTES * 60)

    def take_break(self, resume_seconds: float) -> None:
        """Sit down for a while; the work goes on once rested."""
        actor = self.actor
        self.on_break = True
        self.resume_seconds = resume_seconds
        with resting_for_action(actor):
            actor.start_resting()
        if actor.location:
            actor.location.msg_contents(f"$You() $conj(stop) {self.noun} to rest a while.", from_obj=actor)
        self.wait(BREAK_MINUTES * 60)

    def after_break_spell(self) -> None:
        actor = self.actor
        tiredness = getattr(actor, "tiredness", None)
        rested = tiredness is None or tiredness.value < RESTED_BELOW
        if self.sleeping:
            rested = not actor.is_asleep and not waking.sleep_was_broken(actor)
        if not rested and getattr(actor, "is_resting", False):
            return self.wait(BREAK_MINUTES * 60)
        self.on_break = False
        self.sleeping = False
        if getattr(actor, "is_resting", False):
            actor.stop_resting()
        if actor.location:
            actor.location.msg_contents(f"$You() $conj(get) up and $conj(go) back to {self.noun}.", from_obj=actor)
        self.wait(self.resume_seconds)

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


@contextmanager
def resting_for_action(actor):
    """Lying down as part of what the actor is doing doesn't interrupt it."""
    actor.ndb.resting_for_action = True
    try:
        yield
    finally:
        actor.ndb.resting_for_action = False


def show_initial_progress(action) -> None:
    """The empty bar, right after whatever the command that started it says."""
    if action.pk is not None and action.tick == 0:
        action.show_progress()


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
        """Begin a new action, interrupting the current one. Raises ActionFailed.

        Someone lying down to rest gets up first; someone out cold can't.
        """
        self.interrupt()
        self.get_up()
        action = self.obj.scripts.add(action_class, autostart=False)
        for name, value in attributes.items():
            setattr(action, name, value)
        try:
            seconds = action.at_begin()
            if action.on_stint and not action.fits(seconds):
                raise ActionFailed(f"That alone takes {gameclock.describe_span(seconds)}.")
        except ActionFailed:
            action.delete()
            raise
        getattr(self.obj, "at_action_start", null_func)(action)
        action.wait(seconds)
        delay(0, show_initial_progress, action)
        return action

    def resume(self, plan: dict) -> None:
        """Take up again something put aside (`Action.plan`), if there is still time for it."""
        action_class = class_from_module(plan["action"])
        attributes = dict(plan["attributes"])
        location = self.obj.location
        until = attributes.get("until")
        if until is not None and until <= gameclock.now_seconds() + ROUND_SLACK:
            if location:
                location.msg_contents(f"$You() $conj(finish) {action_class.noun}.", from_obj=self.obj)
            return
        try:
            self.start(action_class, **attributes)
        except ActionFailed as failed:
            return self.obj.msg(str(failed))
        if location:
            location.msg_contents(f"$You() $conj(go) back to {action_class.noun}.", from_obj=self.obj)

    def get_up(self) -> None:
        obj = self.obj
        if getattr(obj, "is_unconscious", False):
            raise ActionFailed("You are out cold.")
        if not getattr(obj, "is_resting", False):
            return
        obj.stop_resting()
        if obj.location:
            obj.location.msg_contents("$You() $conj(stand) up.", from_obj=obj)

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
        if action is not None and action.strenuous and not action.on_break:
            return True
        return getattr(super(), "is_active", False)

    @property
    def exertion(self) -> float:
        """How hard the body works, 1.0 being a walk over open plains; 0 when at ease."""
        action = self.actions.current
        if action is not None and action.strenuous and not action.on_break:
            return action.exertion
        return getattr(super(), "exertion", 0.0)

    @property
    def concealment(self) -> float:
        action = self.actions.current
        return action.concealment if action is not None else 1.0

    def start_resting(self):
        if not self.ndb.resting_for_action:
            self.actions.interrupt()
        getattr(super(), "start_resting", null_func)()

    def die(self):
        self.actions.interrupt(narrate=False)
        getattr(super(), "die", null_func)()

    def at_post_move(self, source_location, move_type="move", **kwargs):
        super().at_post_move(source_location, move_type=move_type, **kwargs)
        if not self.ndb.moving_for_action:
            self.actions.interrupt()
