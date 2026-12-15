"""Leading and riding animals."""

from commands.command import Command
from world.body import GRASP


class CmdLead(Command):
    """Lead an animal; it follows you wherever you walk.

    Usage:
      lead <animal>
    """

    key = "lead"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        name = self.args.strip()
        if not name:
            return caller.msg("Lead what?")

        animal = caller.quiet_search(name, candidates=caller.location.contents)
        if not animal:
            return caller.msg(f"You don't see {name}.")
        if not self.within_reach(animal):
            return
        if not hasattr(animal, "led_by_id") or animal.has_account or animal == caller:
            return caller.msg(f"You can't lead {self.get_display_name(animal)}.")
        if getattr(animal, "is_dead", False):
            return caller.msg(f"{self.get_display_name(animal)} is dead.")
        if hasattr(caller, "body") and not caller.body.can(GRASP):
            return caller.msg("You have nothing to hold a lead with.")
        if animal.leader == caller:
            return caller.msg(f"You are already leading {self.get_display_name(animal)}.")
        if animal.leader:
            return caller.msg(f"{self.get_display_name(animal)} is already being led.")

        animal.led_by_id = caller.id
        self.send_room_message("$You() $conj(take) $obj(animal) by the lead.", mapping={"animal": animal})


class CmdRelease(Command):
    """Stop leading an animal.

    Usage:
      release <animal>
    """

    key = "release"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        name = self.args.strip()
        if not name:
            return caller.msg("Release what?")

        animal = caller.quiet_search(name, candidates=caller.location.contents)
        if not animal or getattr(animal, "leader", None) != caller:
            return caller.msg(f"You are not leading {name}.")

        if animal.rider == caller:
            return caller.msg(f"You are riding {self.get_display_name(animal)}. Dismount first.")

        animal.led_by_id = None
        self.send_room_message("$You() $conj(let) go of $obj(animal).", mapping={"animal": animal})


class CmdMount(Command):
    """Climb onto an animal you can ride.

    Usage:
      mount <animal>
    """

    key = "mount"
    aliases = ["ride"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        name = self.args.strip()
        if not name:
            return caller.msg("Mount what?")
        if not hasattr(caller, "mount"):
            return caller.msg("You can't ride.")
        if caller.mount:
            return caller.msg(f"You are already riding {self.get_display_name(caller.mount)}.")

        animal = caller.quiet_search(name, candidates=caller.location.contents)
        if not animal:
            return caller.msg(f"You don't see {name}.")
        if not self.within_reach(animal):
            return
        if not getattr(animal, "rideable", False):
            return caller.msg(f"You can't ride {self.get_display_name(animal)}.")
        if getattr(animal, "is_dead", False):
            return caller.msg(f"{self.get_display_name(animal)} is dead.")
        if animal.rider:
            return caller.msg(f"{self.get_display_name(animal)} already has a rider.")
        if animal.leader and animal.leader != caller:
            return caller.msg(f"{self.get_display_name(animal)} is being led by someone else.")

        caller.start_riding(animal)
        self.send_room_message("$You() $conj(climb) onto $obj(animal).", mapping={"animal": animal})


class CmdDismount(Command):
    """Get down from the animal you ride.

    Usage:
      dismount
    """

    key = "dismount"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        mount = getattr(caller, "mount", None)
        if not mount:
            return caller.msg("You are not riding anything.")

        caller.stop_riding()
        self.send_room_message("$You() $conj(climb) down from $obj(animal).", mapping={"animal": mount})
