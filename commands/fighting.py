"""Facing wolves and bears."""

import time

from evennia import CmdSet

from world.creatures.predators import Fight, RunAway, predators_in, scare_off
from world.geography import proximity

from .command import Command
from .spans import start_for

SHOUT_COOLDOWN = 10


class CmdFight(Command):
    """Fight a wild animal that has come at you.

    Usage:
      fight
      fight <animal>

    You strike with the best weapon in your hands, round after round. A spear is best
    and keeps teeth at a distance, a knife is something, bare hands are next to nothing.
    Attacked, you fight back without being told. The fighting skill helps.
    """

    key = "fight"
    aliases = ["attack"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        foes = predators_in(caller.location)
        if self.args.strip():
            foe = caller.search(self.args.strip(), candidates=foes) if foes else None
            if foes and not foe:
                return
        else:
            foe = next((obj for obj in foes if proximity.can_see(caller, obj)), None)
        if foe is None:
            return caller.msg("There is nothing to fight here.")
        start_for(self, Fight, f"$You() $conj(turn) to face the {foe.key}.", None, foe_id=foe.id)


class CmdFlee(Command):
    """Run from a wild animal.

    Usage:
      flee

    You run through the first way out you find. Before it attacks you simply get away;
    once it is on you, it may keep up, biting as you run. A fire nearby, a shout
    (see `scare`) or some raw meat dropped away from you may serve you better.
    """

    key = "flee"
    aliases = ["run away"]
    locks = "cmd:all()"

    def func(self):
        start_for(self, RunAway, "$You() $conj(start) running!")


class CmdScare(Command):
    """Shout, wave your arms and make yourself big, to drive an animal off.

    Usage:
      scare

    Works best before it attacks, with a weapon in hand or a dog by your side.
    Any game about will take fright too.
    """

    key = "scare"
    aliases = ["shoo"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if time.monotonic() - (caller.ndb.scared_at or -SHOUT_COOLDOWN) < SHOUT_COOLDOWN:
            return caller.msg("You need to catch your breath first.")
        caller.ndb.scared_at = time.monotonic()
        self.send_room_message("$You() $conj(shout) and $conj(wave) $pron(your) arms.")
        for animal in list(caller.location.contents):
            if getattr(animal, "wild", False) and animal not in predators_in(caller.location) and not animal.is_dead:
                animal.flee()
        had_company = bool(predators_in(caller.location))
        if scare_off(caller):
            caller.msg("It thinks better of it.")
        elif had_company:
            caller.msg("It doesn't seem impressed.")


class FightingCmdSet(CmdSet):
    key = "fighting"

    def at_cmdset_creation(self):
        self.add(CmdFight())
        self.add(CmdFlee())
        self.add(CmdScare())
