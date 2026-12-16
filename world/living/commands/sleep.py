from commands.command import Command


class CmdSleep(Command):
    """Lie down and sleep.

    Usage:
      sleep

    Only sleep pays back the sleep you owe; resting just eases the strain of
    effort. Sleep is deep at night; by day it is shallow and you wake early.
    You wake by yourself once rested, or get up with stand.
    """

    key = "sleep"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not hasattr(caller, "fall_asleep"):
            return caller.msg("You can't sleep.")
        if caller.is_asleep:
            return caller.msg("You are already asleep.")
        if getattr(caller, "is_unconscious", False):
            return caller.msg("You are out cold.")
        if caller.sleep.value < caller.sleep.CAN_SLEEP_FROM:
            return caller.msg("You aren't sleepy enough to fall asleep.")
        caller.fall_asleep()
