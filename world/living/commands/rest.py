from commands.command import Command


class CmdRest(Command):
    """Lie down to rest and get your breath back.

    Usage:
      rest

    Resting eases the strain of effort far faster than standing still, but
    only sleep pays back the sleep you owe. Get up with stand.
    """

    key = "rest"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not hasattr(caller, "is_resting"):
            caller.msg("You can't rest.")
            return
        if caller.is_resting:
            caller.msg("You are already resting. Use 'stand' to get up.")
            return
        caller.start_resting()
        self.send_room_message(
            "$You() $conj(lie) down to rest.",
            sound="You hear something move."
        )
