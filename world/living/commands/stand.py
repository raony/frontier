from commands.command import Command
from world.living import waking


class CmdStand(Command):
    """Stand up from resting, waking up first if you are asleep.

    Usage:
      stand
      wake
      wake <someone>      shake a sleeper by you awake

    Worn out, you can't wake at will: you have to sleep some of it off first.
    Being shaken gets through deeper sleep.
    """

    key = "stand"
    aliases = ["wake"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if self.args.strip() and self.cmdstring == "wake" and getattr(caller, "is_aware", True):
            return self.shake_awake(self.args.strip())
        if not getattr(caller, "is_resting", False):
            caller.msg("You are already standing.")
            return
        if getattr(caller, "is_unconscious", False):
            return caller.msg("You are out cold.")
        if getattr(caller, "is_asleep", False) and not waking.can_wake(caller):
            return caller.msg(waking.why_not(caller))
        caller.stop_resting()
        self.send_room_message(
            "$You() $conj(stand) up.",
            sound="You hear something move."
        )

    def shake_awake(self, name):
        caller = self.caller
        target = caller.search(name)
        if not target or not self.within_reach(target):
            return
        name = self.get_display_name(target)
        if not getattr(target, "is_asleep", False) and not getattr(target, "is_unconscious", False):
            return caller.msg(f"{name} is not asleep.")
        self.send_room_message("$You() $conj(shake) $you(target).", mapping={"target": target})
        if getattr(target, "is_unconscious", False) or not waking.can_wake(target, waking.SHAKEN):
            return caller.msg(f"{name} doesn't wake.")
        target.wake()
