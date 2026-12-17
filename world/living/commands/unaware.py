from evennia import CmdSet
from evennia.commands.cmdhandler import CMD_NOMATCH
from evennia.commands.default.account import CmdOOC, CmdQuit, CmdWho
from evennia.commands.default.comms import CmdChannel
from evennia.commands.default.help import CmdHelp

from commands.command import Command
from .stand import CmdStand


def unaware_message(caller) -> str:
    if getattr(caller, "is_unconscious", False):
        return "You are out cold."
    return "You are asleep. (Type 'wake' to wake up.)"


class CmdUnaware(Command):
    """Anything else, asleep or out cold: you can't."""

    key = CMD_NOMATCH
    locks = "cmd:all()"
    auto_help = False

    def func(self):
        self.caller.msg(unaware_message(self.caller))


class UnawareCmdSet(CmdSet):
    """Asleep or out cold you can only wake, and do out-of-character things."""

    key = "Unaware"
    mergetype = "Replace"
    priority = 50
    no_exits = True
    no_objs = True

    def at_cmdset_creation(self):
        self.add(CmdUnaware())
        self.add(CmdStand())
        self.add(CmdHelp())
        self.add(CmdQuit())
        self.add(CmdWho())
        self.add(CmdOOC())
        self.add(CmdChannel())
