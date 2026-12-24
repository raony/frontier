"""How tame animals keep themselves fed and watered on every metabolism tick.

Out in the land, a grazing animal crops the grass and a dog catches or scavenges what it
can; both find a trickle of water where the region has any. Indoors, or where the land
is bare, they depend on what is put before them: food lying by them and any open water.

They doze whenever they stand about, so they need no long sleep.
"""

from __future__ import annotations

from world.geography import proximity
from world.physical.liquid import Liquid

LEAST_WATER = 0.5
LEAST_FORAGE = 0.5
FILL_IN_HOURS = 3.0
DOZE_PER_HOUR = 2.0


def water_near(animal):
    return next(
        (
            obj
            for obj in animal.location.contents
            if isinstance(obj, Liquid) and obj.potable and obj.weight.value > 0
        ),
        None,
    )


def region_offers(location, quality) -> float:
    """`quality` of the region an area lies in, 0 anywhere else."""
    from world.geography.lattice import region_of

    cell = getattr(location, "cell", None)
    return quality(region_of(cell)) if cell is not None else 0.0


def drink(animal, hours: float) -> bool:
    from world.geography.worldmap import water_quality

    thirst = animal.thirst
    if thirst.level < 1:
        return False
    source = water_near(animal)
    if source is not None:
        amount = min(source.weight.value, thirst.wanted, thirst.room)
        if amount > 0:
            animal.drink(source.drain(amount))
            animal.location.msg_contents("$You() $conj(drink) some water.", from_obj=animal)
        return amount > 0
    if region_offers(animal.location, water_quality) < LEAST_WATER:
        return False
    return thirst.take_in(min(thirst.wanted, thirst.capacity / FILL_IN_HOURS * hours)) > 0


def feed(animal, hours: float) -> bool:
    from world.geography.worldmap import forage_quality

    hunger = animal.hunger
    if hunger.level < 1:
        return False
    for obj in animal.location.contents:
        food = getattr(obj, "food", None)
        if food is None or not animal.eats_found_food or not hasattr(food, "eat") or not proximity.together(animal, obj):
            continue
        if food.calories > 0 and food.eat(animal):
            animal.location.msg_contents("$You() $conj(eat) some of the food lying about.", from_obj=animal)
            return True
    if region_offers(animal.location, forage_quality) < LEAST_FORAGE or not animal.feeds_off_the_land:
        return False
    wanted = min(hunger.wanted, hunger.capacity / FILL_IN_HOURS * hours * animal.feeds_off_the_land)
    return hunger.take_in(wanted) > 0


def keep_up(animal, hours: float) -> None:
    if animal.is_dead or not animal.is_aware or animal.location is None:
        return
    drink(animal, hours)
    if not animal.is_active and not animal.is_asleep:
        animal.sleep.decrease(DOZE_PER_HOUR * hours)
    if not animal.rider:
        feed(animal, hours)
