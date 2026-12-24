from commands.command import Command
from commands.spans import check_span, intention
from world import gameclock
from world.actions import ActionFailed
from world.climate.outdoors import reaching
from world.climate.shelter import sleep_quality


class CmdSleep(Command):
    """Lie down and sleep.

    Usage:
      sleep
      sleep <time>        sleep 6h, sleep until dawn

    Only sleep pays back the sleep you owe; resting just eases the strain of
    effort. Sleep is deep at night; by day it is shallow and you wake early.
    You wake by yourself once rested, or get up with stand. Given a time you
    get up when it is over.

    Out in the land you sleep better, and warmer, on some bedding (search for
    bedding), and out of the rain (build shelter).
    """

    key = "sleep"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not hasattr(caller, "fall_asleep"):
            return caller.msg("You can't sleep.")
        extra, seconds = gameclock.split_span(self.args)
        if extra:
            return caller.msg("Sleep for how long? For example: sleep 6h, sleep until dawn.")
        try:
            check_span(seconds)
        except ActionFailed as failed:
            return caller.msg(str(failed))
        if caller.is_asleep:
            return caller.msg("You are already asleep.")
        if getattr(caller, "is_unconscious", False):
            return caller.msg("You are out cold.")
        if caller.sleep.value < caller.sleep.CAN_SLEEP_FROM:
            return caller.msg("You aren't sleepy enough to fall asleep.")
        if seconds is not None:
            caller.lie_until(gameclock.now_seconds() + seconds)
            caller.msg(intention(seconds, "sleep"))
        caller.fall_asleep()
        if sleep_quality(caller) < 1:
            caller.msg("You sleep badly out here." if reaching(caller).falling else "The bare ground is hard and cold.")
