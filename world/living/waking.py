"""What it takes to wake someone up.

Sleep holds on by the hours of sleep still owed: someone wakes at will only below
WAKE_BELOW, so whoever drops off worn out has to sleep some of it off first. A
stimulus (feeling uncomfortable, being shaken, pain) gets through deeper sleep.

Thirst, hunger, cold and heat cut both ways. While the body copes they are discomforts:
one that sets in or gets worse in your sleep wakes you. Once they turn severe their
conditions dull the mind (the "stupor" effect of a stage, in hours of sleep owed) and
make waking harder, until nothing wakes you.
"""

from __future__ import annotations

WAKE_BELOW = 24
AT_WILL = 0
DISCOMFORT = 12
SHAKEN = 24
PAIN = 72
NOTED = "discomforts"
BROKEN = "sleep_broken"
CATEGORY = "metabolism"

WOKEN_BY = {
    "thirst": "Your mouth is parched.",
    "hunger": "Hunger gnaws at you.",
    "cold": "You are cold.",
    "heat": "You are hot and sticky.",
    "bleeding": "Something warm and wet runs over your skin.",
}
NEED_LEVEL_FELT = 2


def stupor(creature) -> float:
    health = getattr(creature, "health", None)
    return sum(health.effects("stupor")) if health is not None else 0.0


def can_wake(creature, stimulus: float = AT_WILL) -> bool:
    return creature.sleep.value < WAKE_BELOW + stimulus - stupor(creature)


def why_not(creature) -> str:
    """What keeps someone who tries to wake asleep."""
    if creature.sleep.value < WAKE_BELOW:
        return "You try to wake, but your mind won't clear."
    return "You are too tired to wake."


def discomforts(creature) -> dict[str, int]:
    """What troubles a sleeper, and how badly."""
    found = {}
    for need in ("thirst", "hunger"):
        level = getattr(creature, need).level
        if level >= NEED_LEVEL_FELT:
            found[need] = level
    injuries = getattr(creature, "injuries", None)
    if injuries is not None and injuries.is_bleeding:
        found["bleeding"] = 1
    thermal = getattr(creature, "thermal", None)
    if thermal is not None:
        feeling = thermal.feeling
        if feeling in ("cold", "freezing"):
            found["cold"] = 2 if feeling == "freezing" else 1
        elif feeling in ("hot", "sweltering"):
            found["heat"] = 2 if feeling == "sweltering" else 1
    return found


def note_discomforts(creature) -> None:
    """Whatever already troubles someone as they drop off won't wake them later."""
    creature.attributes.add(NOTED, discomforts(creature), category=CATEGORY)
    creature.attributes.remove(BROKEN, category=CATEGORY)


def stir(creature) -> bool:
    """Wake a sleeper whom something new troubles, if it can get through. True if it did."""
    noted = dict(creature.attributes.get(NOTED, default={}, category=CATEGORY))
    now = discomforts(creature)
    troubles = [name for name, level in now.items() if level > noted.get(name, 0)]
    if not troubles:
        creature.attributes.add(NOTED, now, category=CATEGORY)
        return False
    if not can_wake(creature, DISCOMFORT):
        return False
    creature.wake()
    creature.msg(WOKEN_BY[troubles[0]])
    creature.attributes.add(BROKEN, True, category=CATEGORY)
    return True


def sleep_was_broken(creature) -> bool:
    return bool(creature.attributes.get(BROKEN, category=CATEGORY))


def forget_broken_sleep(creature) -> None:
    creature.attributes.remove(BROKEN, category=CATEGORY)
