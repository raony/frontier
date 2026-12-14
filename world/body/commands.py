"""Builder commands to injure and heal bodies."""

from commands.command import Command


class CmdSever(Command):
    """Remove a body part (and everything attached to it) from a creature.

    Usage:
      @sever <target> = <part>

    Examples:
      @sever me = left hand
      @sever Bob = right leg
    """

    key = "@sever"
    locks = "cmd:perm(Builder)"
    help_category = "Building"

    def func(self):
        caller = self.caller
        if not self.lhs or not self.rhs:
            return caller.msg("Usage: @sever <target> = <part>")

        target = caller.search(self.lhs, global_search=True)
        if not target:
            return
        if not hasattr(target, "body"):
            return caller.msg(f"{target.get_display_name(caller)} has no body.")

        lost = target.body.lose(self.rhs.strip().lower())
        if not lost:
            return caller.msg(f"{target.get_display_name(caller)} has no {self.rhs.strip()}.")
        caller.msg(f"{target.get_display_name(caller)} loses: {', '.join(part.name for part in lost)}.")


class CmdRestoreBody(Command):
    """Restore a creature's lost body parts.

    Usage:
      @restorebody <target>
      @restorebody <target> = <part>
    """

    key = "@restorebody"
    locks = "cmd:perm(Builder)"
    help_category = "Building"

    def func(self):
        caller = self.caller
        if not self.lhs:
            return caller.msg("Usage: @restorebody <target> [= <part>]")

        target = caller.search(self.lhs, global_search=True)
        if not target:
            return
        if not hasattr(target, "body"):
            return caller.msg(f"{target.get_display_name(caller)} has no body.")

        try:
            target.body.restore(self.rhs.strip().lower() if self.rhs else None)
        except ValueError as err:
            return caller.msg(str(err))
        caller.msg(f"{target.get_display_name(caller)}'s body is restored.")
