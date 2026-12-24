"""How people get hurt without anyone attacking them: falls, slips of the knife, frost."""

from __future__ import annotations

import random

from world.actions.seek import skill_value
from world.geography import proximity
from world.temperature.thermal import wind_on

FALL_PER_MILE = {"plains": 0.0005, "forest": 0.002, "hills": 0.003, "mountains": 0.01, "marsh": 0.003, "beach": 0.0005}
IN_THE_DARK = 5.0
WORN_OUT = 2.0
WORN_OUT_FROM = 45
ON_SNOW = 1.5
HARD_FALL = {"mountains": 0.25, "hills": 0.1}
SLIP_PER_HOUR = 0.03
BURN_CHANCE = 0.15
FROST_BELOW = -4.0
WIND_CHILLS = 0.7
FROST_PER_CLO = 9.0
FROST_HOURS = 100.0
FROZEN_PARTS = ("left hand", "right hand", "left foot", "right foot")


def fall_chance(walker, area) -> float:
    """The chance of a bad fall on the mile into `area`."""
    from world.geography.pace import pace_of

    biome = getattr(area, "biome", None)
    if biome is None or getattr(walker, "mount", None):
        return 0.0
    chance = FALL_PER_MILE.get(biome.key, 0.0) * pace_of(walker).exertion**1.5
    if not proximity.can_look(walker):
        chance *= IN_THE_DARK
    if walker.tiredness.value >= WORN_OUT_FROM:
        chance *= WORN_OUT
    if getattr(area, "snow", 0) > 5:
        chance *= ON_SNOW
    burden = getattr(walker, "burden", None)
    if burden is not None:
        chance *= burden.movement_factor
    return min(0.5, chance / max(0.3, getattr(walker, "agility", 1.0)))


def may_fall(walker, area) -> bool:
    """Someone who has just walked into `area` may have had a fall on the way."""
    if not hasattr(walker, "injuries") or random.random() >= fall_chance(walker, area):
        return False
    side = random.choice(("left", "right"))
    force = random.uniform(0.1, 0.5) + HARD_FALL.get(area.biome.key, 0.0)
    walker.msg("You lose your footing and fall hard.")
    if walker.location:
        walker.location.msg_contents("$You() $conj(come) in limping from a fall.", from_obj=walker, exclude=(walker,))
    if force > 0.55:
        walker.injuries.hurt("fracture", force - 0.2, f"{side} {random.choice(('leg', 'arm'))}")
    else:
        walker.injuries.hurt("sprain", force, f"{side} {random.choice(('foot', 'foot', 'hand'))}")
    if force > 0.3:
        walker.injuries.hurt("bruise", force * 0.8)
    return True


def may_slip(worker, minutes: float, skill: str) -> bool:
    """A blade or a stone may slip while working with it: less with practice."""
    if not hasattr(worker, "injuries"):
        return False
    chance = SLIP_PER_HOUR * minutes / 60 / (1 + skill_value(worker, skill))
    if random.random() >= chance:
        return False
    worker.msg("Your hand slips.")
    worker.injuries.hurt("cut", random.uniform(0.08, 0.4), random.choice(("left hand", "right hand")))
    return True


def may_burn(cook) -> bool:
    """Someone fumbling over a fire may burn their hand."""
    if not hasattr(cook, "injuries") or random.random() >= BURN_CHANCE:
        return False
    cook.msg("You burn your hand on the fire.")
    cook.injuries.hurt("burn", random.uniform(0.05, 0.3), random.choice(("left hand", "right hand")))
    return True


def feel_the_frost(creature, hours: float) -> None:
    """Bare hands and feet freeze in hard frost, the faster the harder it blows."""
    if creature.natural_insulation or creature.is_dead:
        return
    air = creature.thermal.ambient - WIND_CHILLS * wind_on(creature)
    if air >= FROST_BELOW:
        return
    covered = creature.thermal.part_insulation()
    for part in FROZEN_PARTS:
        bite = FROST_BELOW - air - FROST_PER_CLO * covered.get(part, 0.0)
        if bite <= 0 or not creature.body.has(part):
            continue
        frozen = next((w for w in creature.injuries.wounds if w["kind"] == "frostbite" and w["part"] == part), None)
        severity = (frozen["severity"] if frozen else 0.0) + bite * hours / FROST_HOURS
        if severity >= 1:
            creature.msg(f"Your {part} is dead and black. It is lost.")
            creature.body.lose(part)
        elif frozen:
            creature.injuries.change("frostbite", part, severity=severity)
        else:
            creature.injuries.hurt("frostbite", severity, part)
