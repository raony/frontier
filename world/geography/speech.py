"""How far a voice carries: a whisper to whoever is by you, a shout to the next areas."""

from __future__ import annotations

from evennia.utils.utils import iter_to_str

from commands.command import Command
from commands.spans import start_for
from world.living import waking

from . import proximity
from .hiding import Hide
from .lattice import step_name
from .places import Area, area_at


def listeners(location) -> list:
    return [obj for obj in location.contents if hasattr(obj, "vision")]


def rouse_sleepers(location, stimulus_near: float, stimulus_far: float | None, source) -> None:
    """A noise made by `source` may wake those asleep in `location`."""
    for creature in listeners(location):
        if creature == source or not getattr(creature, "is_asleep", False) or getattr(creature, "is_unconscious", False):
            continue
        stimulus = stimulus_near if proximity.together(creature, source) else stimulus_far
        if stimulus is not None and waking.can_wake(creature, stimulus):
            creature.wake()


class CmdWhisper(Command):
    """Speak so that only whoever is right by you can hear.

    Usage:
      whisper <message>
      whisper <someone> = <message>

    Out in the open, those farther off hear nothing.
    """

    key = "whisper"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        name, message = (self.lhs, self.rhs) if self.rhs is not None else ("", self.args.strip())
        if not message:
            return caller.msg("Whisper what?")
        if name:
            target = caller.search(name)
            if not target or not self.within_reach(target):
                return
            hearers = [target]
        else:
            hearers = [
                obj for obj in listeners(caller.location) if obj != caller and proximity.together(caller, obj)
            ]
        if not hearers:
            return caller.msg("There is nobody close enough to hear a whisper.")
        names = iter_to_str([self.get_display_name(obj) for obj in hearers])
        caller.msg(f'You whisper to {names}, "{message}"')
        for hearer in hearers:
            who = caller.get_display_name(hearer, command_narration=True)
            hearer.msg(f'{who} whispers, "{message}"', from_obj=caller)


class CmdHide(Command):
    """Take cover, so that others have to notice you first.

    Usage:
      hide
      hide stop            come out again

    It takes a few minutes and works best in the forest; the stealth skill helps. Whoever
    comes right up to you finds you. Moving on, talking or setting to work gives you away.
    Lying hidden, you can also wait for game to come near.
    """

    key = "hide"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if self.args.strip().lower() in ("stop", "off"):
            if not caller.hidden:
                return caller.msg("You aren't hiding.")
            return caller.come_out()
        start_for(self, Hide, "$You() $conj(look) for cover.")


class CmdShout(Command):
    """Shout, to be heard a long way off.

    Usage:
      shout <message>

    Everyone in the area hears you, and so do those in the areas around,
    who can tell which way the shout came from. It wakes most sleepers.
    """

    key = "shout"
    aliases = ["yell"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        message = self.args.strip()
        if not message:
            return caller.msg("Shout what?")
        here = caller.location
        if hasattr(caller, "come_out"):
            caller.come_out()
        rouse_sleepers(here, waking.SHAKEN, waking.DISCOMFORT, caller)
        caller.msg(f'You shout, "{message}"')
        for hearer in listeners(here):
            if hearer != caller:
                who = caller.get_display_name(hearer, command_narration=True)
                hearer.msg(f'{who} shouts, "{message}"', from_obj=caller)
        if not isinstance(here, Area) or here.cell is None:
            return
        for cell in here.cell.neighbors():
            area = area_at(cell)
            if area is not None:
                way = step_name(cell, here.cell)
                rouse_sleepers(area, waking.AT_WILL, waking.AT_WILL, caller)
                for hearer in listeners(area):
                    hearer.msg(f'Someone shouts from the {way}, "{message}"', from_obj=caller)
