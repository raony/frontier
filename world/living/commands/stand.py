from commands.command import Command


class CmdStand(Command):
    """Stand up from resting, waking up first if you are asleep.

    Usage:
      stand
    """

    key = "stand"
    aliases = ["wake"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not getattr(caller, "is_resting", False):
            caller.msg("You are already standing.")
            return
        if getattr(caller, "is_unconscious", False):
            return caller.msg("You are out cold.")
        caller.stop_resting()
        self.send_room_message(
            "$You() $conj(stand) up.",
            sound="You hear something move."
        )
