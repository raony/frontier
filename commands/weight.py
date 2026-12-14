"""Builder commands to set an object's physical size."""

from .command import Command


class CmdSetPhysical(Command):
    """Set the weight (grams) or volume (millilitres) of an object.

    Usage:
      @setweight <object> = <grams>
      @setvolume <object> = <millilitres>
    """

    key = "@setweight"
    aliases = ["@setvolume"]
    locks = "cmd:perm(Builder)"
    help_category = "Building"

    def func(self):
        caller = self.caller
        prop = "volume" if self.cmdstring.lstrip("@") == "setvolume" else "weight"
        unit = "ml" if prop == "volume" else "g"

        if not self.lhs or not self.rhs:
            return caller.msg(f"Usage: {self.cmdstring} <object> = <{unit}>")

        obj = caller.search(self.lhs)
        if not obj:
            return
        if not hasattr(obj, prop):
            return caller.msg(f"{obj.get_display_name(caller)} has no {prop}.")

        try:
            value = float(self.rhs)
        except ValueError:
            return caller.msg(f"{self.rhs} is not a number.")
        if value < 0:
            return caller.msg(f"The {prop} can't be negative.")

        getattr(obj, prop).value = int(value) if value.is_integer() else value
        caller.msg(f"{obj.get_display_name(caller)} now has a {prop} of {self.rhs.strip()}{unit}.")
