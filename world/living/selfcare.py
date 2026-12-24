"""Looking after yourself: a person drinks and eats when thirsty or hungry, from what
they carry or the water they are by (filling their skins there), sits down to rest when
tired and left idle, and goes back to sleep when something woke them in the night. With
nothing left to drink at a long task they go to the nearest water they know and come
back (`world.geography.fetch_water`).

It runs on every metabolism tick, whether the player is busy, idle or away, so
with enough supplies a character can be left at a long task. Strenuous work
takes its own rest breaks (see `world.actions.action`).
"""

from __future__ import annotations

from world.actions.action import BREAK_TIRED, resting_for_action
from world.geography import proximity
from world.living import waking
from world.physical.liquid import LiquidContainer, LiquidContainerMixin, WaterSource
from world.utils import narrate

IDLE_SECONDS = 300
DESPERATE_LEVEL = 2
SAFE_ENOUGH = 0.03


def carried(person) -> list:
    """Everything on the person: in hand, worn, and inside what they carry."""
    found = []
    pending = list(person.contents)
    while pending:
        obj = pending.pop(0)
        if obj.tags.has("living_being", category="living_state"):
            continue
        found.append(obj)
        pending.extend(obj.contents)
    return found


def drink_from(person, liquid, vessel) -> bool:
    """Drink as much of `liquid` as is wanted and fits. True if anything was drunk."""
    thirst = person.thirst
    amount = min(liquid.weight.value, thirst.wanted, thirst.room)
    if amount <= 0:
        return False
    person.drink(liquid.drain(amount))
    narrate(person, "$You() $conj(take) a drink from $obj(vessel).", vessel=vessel)
    return True


def water_by(person):
    """Fresh water right by the person."""
    location = person.location
    if location is None:
        return None
    return next(
        (obj for obj in location.contents if isinstance(obj, WaterSource) and proximity.together(person, obj)), None
    )


def fill_skins(person, source) -> list:
    """Top up everything carried that holds water, but no clean water with murky. Returns
    what was filled."""
    filled = [
        vessel
        for vessel in carried(person)
        if isinstance(vessel, LiquidContainer)
        and not vessel.is_full
        and not (source.is_murky and vessel.liquid and not vessel.liquid.is_murky)
        and vessel.fill(source)
    ]
    for vessel in filled:
        narrate(person, "$You() $conj(fill) $obj(vessel) from $obj(source).", vessel=vessel, source=source)
    return filled


def drink_from_what_is_at_hand(person) -> bool:
    """Thirsty, drink from the water by you, else from water carried anywhere. True if
    anything was drunk."""
    if person.thirst.level < 1:
        return False
    source = water_by(person)
    desperate = person.thirst.level >= DESPERATE_LEVEL
    if source is not None and (desperate or not source.is_murky):
        drank = drink_from(person, source, source)
        fill_skins(person, source)
        return drank
    drank = False
    for container in carried(person):
        if person.thirst.level < 1:
            break
        if not isinstance(container, LiquidContainerMixin):
            continue
        liquid = container.liquid
        if liquid and getattr(liquid, "potable", False) and (desperate or not liquid.is_murky):
            drank = drink_from(person, liquid, container) or drank
    return drank


def go_for_water(person) -> bool:
    """Thirsty at a long task with nothing left to drink, go to the nearest known water."""
    if person.thirst.level < 1:
        return False
    from world.geography.fetch_water import fetch_water

    return fetch_water(person)


def eat_from_what_you_carry(person) -> bool:
    """Hungry, eat from food carried anywhere until the hunger passes, the safest first; raw
    meat and what has gone bad only when very hungry. True if anything was eaten."""
    hunger = person.hunger
    ate = False
    edible = [obj for obj in carried(person) if hasattr(getattr(obj, "food", None), "risk")]
    for food in sorted(edible, key=lambda obj: obj.food.risk):
        if hunger.level < 1 or hunger.room <= 0:
            break
        handler = food.food
        if handler.risk > SAFE_ENOUGH and hunger.level < DESPERATE_LEVEL:
            break
        if handler.calories <= 0 or not handler.can_eat(person):
            continue
        narrate(person, "$You() $conj(eat) some $obj(food).", food=food)
        while hunger.level >= 1 and handler.calories > 0 and handler.eat(person):
            ate = True
    return ate


def is_idle(person) -> bool:
    idle = person.idle_time
    return idle is None or idle >= IDLE_SECONDS


def rest_if_tired(person) -> bool:
    """Tired and left idle, sit down to rest. True if they did."""
    if person.is_resting or person.actions.busy or person.tiredness.value < BREAK_TIRED or not is_idle(person):
        return False
    person.start_resting()
    if person.location:
        person.location.msg_contents("$You() $conj(sit) down to rest.", from_obj=person)
    return True


def go_back_to_sleep(person) -> bool:
    """Woken by some discomfort and left idle, drop off again. True if they did."""
    if not waking.sleep_was_broken(person) or not person.is_resting or not is_idle(person):
        return False
    if person.sleep.value < person.sleep.CAN_SLEEP_FROM:
        waking.forget_broken_sleep(person)
        return False
    person.msg("You drift back to sleep.")
    with resting_for_action(person):
        person.fall_asleep()
    return True


def look_after(person) -> None:
    if getattr(person, "is_dead", False) or not getattr(person, "is_aware", True):
        return
    drink_from_what_is_at_hand(person)
    eat_from_what_you_carry(person)
    if go_for_water(person):
        return
    if not go_back_to_sleep(person):
        rest_if_tired(person)
