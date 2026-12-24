from commands.command import Command
from commands.spans import check_span, intention
from world import gameclock
from world.actions import ActionFailed


class CmdRest(Command):
    """Lie down to rest and get your breath back.

    Usage:
      rest
      rest <time>        rest 2h, rest until dawn

    Resting eases the strain of effort far faster than standing still, but
    only sleep pays back the sleep you owe. Get up with stand; given a time
    you get up by yourself when it is over.
    """

    key = "rest"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not hasattr(caller, "is_resting"):
            return caller.msg("You can't rest.")
        extra, seconds = gameclock.split_span(self.args)
        if extra:
            return caller.msg("Rest for how long? For example: rest 2h, rest until dawn.")
        try:
            check_span(seconds)
        except ActionFailed as failed:
            return caller.msg(str(failed))
        if caller.is_resting and seconds is None:
            return caller.msg("You are already resting. Use 'stand' to get up.")
        if not caller.is_resting:
            caller.start_resting()
            self.send_room_message("$You() $conj(lie) down to rest.", sound="You hear something move.")
        if seconds is not None:
            caller.lie_until(gameclock.now_seconds() + seconds)
            caller.msg(intention(seconds, "rest"))
