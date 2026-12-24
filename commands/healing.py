"""Tending wounds and easing fevers."""

from evennia import CmdSet

from world.geography import proximity
from world.health.illness import FEVER
from world.health.treatment import Treat, WillowBark
from world.living.cooking import in_reach

from .command import Command
from .spans import start_for

WILLOW_HOURS = 6


class CmdTreat(Command):
    """Tend a wound, your own or someone else's.

    Usage:
      treat                    the worst of your wounds
      treat <part>             treat left leg
      treat <someone>          treat bob, treat dog
      treat <someone> = <part>

    You do what you can with what you carry or have by you: stop the blood and
    dress it with a bandage, yarrow or moss, wash it with water (the cleaner the
    better: boil it), splint a broken bone with a stick and a cord. A dirty wound can
    fester and kill. The healing skill makes you quicker and more thorough.

    `make bandage` cuts a shirt into strips; `search for herbs` finds yarrow, moss
    and willow bark.
    """

    key = "treat"
    aliases = ["bandage", "tend"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        patient, part = caller, None
        if self.rhs is not None:
            patient, part = caller.search(self.lhs), self.rhs.strip().lower()
        elif self.args.strip():
            word = self.args.strip().lower()
            if caller.body.plan.part(word):
                part = word
            else:
                patient = caller if word in ("me", "self") else caller.search(self.args.strip())
        if not patient:
            return
        if not hasattr(patient, "injuries"):
            return caller.msg("There is nothing to treat there.")
        if not proximity.together(caller, patient):
            return caller.msg("They are too far away. Approach them first.")
        wound = patient.injuries.worst(part)
        if wound is None:
            whose = "You have" if patient == caller else f"{self.get_display_name(patient)} has"
            return caller.msg(f"{whose} no wound{f' on the {part}' if part else 's'} to treat.")
        start_for(
            self,
            Treat,
            f"$You() $conj(start) tending {'a wound' if patient == caller else 'to $you(patient)'}.",
            None,
            {"patient": patient},
            patient_id=patient.id,
            kind=wound["kind"],
            part=wound["part"],
        )


class CmdChew(Command):
    """Chew willow bark against a fever.

    Usage:
      chew willow

    It takes the edge off a fever and helps it pass.
    """

    key = "chew"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        bark = next((obj for obj in in_reach(caller) if isinstance(obj, WillowBark)), None)
        if bark is None:
            return caller.msg("You have nothing to chew on; willow bark would help against a fever.")
        bark.delete()
        self.send_room_message("$You() $conj(chew) some willow bark.")
        if caller.illness.ease(FEVER.key, WILLOW_HOURS):
            caller.msg("It is bitter, but your head feels a little clearer.")


class HealingCmdSet(CmdSet):
    key = "healing"

    def at_cmdset_creation(self):
        self.add(CmdTreat())
        self.add(CmdChew())
