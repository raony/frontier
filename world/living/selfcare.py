"""Looking after yourself: a person drinks and eats from what they carry when
thirsty or hungry, sits down to rest when tired and left idle, and goes back to sleep
when something woke them in the night.

It runs on every metabolism tick, whether the player is busy, idle or away, so
with enough supplies a character can be left at a long task. Strenuous work
takes its own rest breaks (see `world.actions.action`).
"""

from __future__ import annotations

from world.actions.action import BREAK_TIRED
from world.living import waking
from world.physical.liquid import LiquidContainerMixin

IDLE_SECONDS = 300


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


def drink_from_what_you_carry(person) -> bool:
    """Thirsty, take a drink from water carried anywhere. True if anything was drunk."""
    thirst = person.thirst
    drank = False
    for container in carried(person):
        if thirst.level < 1 or min(thirst.wanted, thirst.room) <= 0:
            break
        if not isinstance(container, LiquidContainerMixin):
            continue
        liquid = container.liquid
        if not liquid or not getattr(liquid, "potable", False) or liquid.weight.value <= 0:
            continue
        amount = min(liquid.weight.value, thirst.wanted, thirst.room)
        person.drink(liquid.drain(amount))
        drank = True
        if person.location:
            person.location.msg_contents(
                "$You() $conj(take) a drink from $obj(container).", from_obj=person, mapping={"container": container}
            )
    return drank


def eat_from_what_you_carry(person) -> bool:
    """Hungry, eat from food carried anywhere until the hunger passes. True if anything was eaten."""
    hunger = person.hunger
    ate = False
    for food in carried(person):
        if hunger.level < 1 or hunger.room <= 0:
            break
        handler = getattr(food, "food", None)
        if handler is None or not hasattr(handler, "eat") or handler.calories <= 0 or not handler.can_eat(person):
            continue
        if person.location:
            person.location.msg_contents("$You() $conj(eat) some $obj(food).", from_obj=person, mapping={"food": food})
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
    person.fall_asleep()
    return True


def look_after(person) -> None:
    if getattr(person, "is_dead", False) or not getattr(person, "is_aware", True):
        return
    drink_from_what_you_carry(person)
    eat_from_what_you_carry(person)
    if not go_back_to_sleep(person):
        rest_if_tired(person)
