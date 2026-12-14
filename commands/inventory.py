"""Inventory listing."""

from evennia.utils import utils

from commands.command import Command


class CmdInventory(Command):
    """List what you are carrying, holding and wearing.

    Usage:
      inventory
      inv
      i
    """

    key = "inventory"
    aliases = ["inv", "i"]
    locks = "cmd:all()"
    arg_regex = r"$"

    def func(self):
        caller = self.caller
        if not caller.contents:
            return caller.msg("You are not carrying anything.")

        lines = ["You are carrying:"]
        for name, _desc, _objs in utils.group_objects_by_key_and_desc(caller.contents, caller=caller):
            lines.append(f"  {name}")
        caller.msg(text=("\n".join(lines), {"type": "inventory"}))
