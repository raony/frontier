"""Seeing and setting abilities."""

from evennia.utils.evtable import EvTable

from commands.command import Command
from world.living.abilities import ABILITIES, describe


class CmdAbilities(Command):
    """
    Show your abilities, and which of them are weakened right now (by cold,
    thirst, hunger, lack of sleep...).

    Usage:
      abilities
    """

    key = "abilities"
    aliases = ["abi"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        handler = getattr(caller, "abilities", None)
        if handler is None:
            return caller.msg("You have no abilities to speak of.")
        table = EvTable("Ability", "Level", border="header")
        for key in ABILITIES:
            level = describe(handler.get(key))
            if handler.weakened(key):
                level = f"{level} (weakened)"
            table.add_row(key.title(), level)
        caller.msg(str(table))


class CmdSetAbility(Command):
    """
    Set an ability of a creature (1.0 is an average adult human).

    Usage:
      setability <target> = <ability> : <value>
      setability <target> = <ability> : reset
    """

    key = "setability"
    aliases = ["@setability"]
    locks = "cmd:perm(Builders) or perm(Developer) or perm(Admin)"

    def func(self):
        caller = self.caller
        usage = "Usage: setability <target> = <ability> : <value|reset>"
        if not self.rhs or ":" not in self.rhs or not self.lhs:
            return caller.msg(usage)
        key, value = [part.strip().lower() for part in self.rhs.split(":", 1)]
        if key not in ABILITIES:
            return caller.msg(f"Abilities are {', '.join(ABILITIES)}.")
        target = caller.search(self.lhs, global_search=True)
        if not target:
            return
        handler = getattr(target, "abilities", None)
        if handler is None:
            return caller.msg(f"{self.get_display_name(target)} has no abilities.")
        if value == "reset":
            handler.reset(key)
        else:
            try:
                handler.set(key, float(value))
            except ValueError:
                return caller.msg("The value must be a number above zero.")
        caller.msg(f"{self.get_display_name(target)}'s {key} is now {handler.natural(key):.2f}.")
