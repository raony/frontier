"""Commands for timed actions."""

from evennia import CmdSet

from commands.command import Command


class CmdStop(Command):
    """Stop what you are doing: travelling, foraging...

    Usage:
      stop
    """

    key = "stop"
    aliases = ["halt"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        actions = getattr(caller, "actions", None)
        if actions is None or not actions.interrupt():
            caller.msg("You aren't doing anything.")


class ActionCmdSet(CmdSet):
    key = "actions"

    def at_cmdset_creation(self):
        self.add(CmdStop())
