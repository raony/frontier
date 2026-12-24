"""How hard someone presses on when they walk or ride: slow, steady or forced.

A `Pace` multiplies the time a mile takes, the strain of that mile and the food, water
and warmth burnt an hour. Going slowly also hides you better and leaves more time to
notice game.
"""

from __future__ import annotations

from dataclasses import dataclass

from commands.command import Command

CATEGORY = "geography"


@dataclass(frozen=True)
class Pace:
    key: str
    minutes: float
    strain: float
    exertion: float
    concealment: float
    notices: float
    describes: str


STEADY = Pace("steady", 1.0, 1.0, 1.0, 1.0, 1.0, "You walk at a steady pace.")
PACES = {
    pace.key: pace
    for pace in (
        Pace("slow", 1.35, 0.6, 0.65, 0.75, 1.5, "You take it slowly: easier going, and you notice more."),
        STEADY,
        Pace("forced", 0.7, 1.9, 1.7, 1.0, 0.5, "You press on hard: faster, and far more tiring."),
    )
}


def pace_of(creature) -> Pace:
    if not hasattr(creature, "attributes"):
        return STEADY
    return PACES.get(creature.attributes.get("pace", default=STEADY.key, category=CATEGORY), STEADY)


def set_pace(creature, key: str) -> Pace:
    creature.attributes.add("pace", key, category=CATEGORY)
    return PACES[key]


class CmdPace(Command):
    """Choose how hard you press on when you walk or ride.

    Usage:
      pace                    tell your pace
      pace slow|steady|forced

    Slow takes a third longer but is much less tiring, scares fewer animals and lets
    you notice more. Forced is about a third quicker and nearly twice as tiring. It
    holds until you change it, and counts from the next stretch you walk.
    """

    key = "pace"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        wanted = self.args.strip().lower()
        if not wanted:
            return caller.msg(pace_of(caller).describes)
        found = next((key for key in PACES if key.startswith(wanted)), None)
        if found is None:
            return caller.msg("Your pace can be slow, steady or forced.")
        caller.msg(set_pace(caller, found).describes)
