"""Eat command for consuming Food objects."""

from commands.command import Command
from commands.spans import start_for
from world.living.cooking import Meal


class CmdEat(Command):
    """Eat an edible item to reduce hunger.

    Usage:
      eat <item>           a bite
      eat all <item>       a meal, until you have had enough

    Examples:
      eat apple
      eat bread
      eat roasted chicken

    Takes one bite of food you hold. Hunger eases at once, but strength
    comes back slowly over a few hours; when you are full you can't eat
    any more. Big foods take several bites; a meal takes a while.

    Raw meat, and food that is going bad or rotten, can make you sick. Cook it
    (see `cook`), or dry it to keep.
    """

    key = "eat"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        target = self.args.strip()

        whole_meal = target.lower().startswith("all ")
        if whole_meal:
            target = target[4:].strip()

        if not target:
            return caller.msg("What do you want to eat?")

        body = getattr(caller, "body", None)
        if body is not None and not body.can("eat"):
            return caller.msg("You have no mouth to eat with.")

        obj = caller.search_item(target)
        if not obj:
            return caller.msg(f"You don't have {target}.")
        if not self.within_reach(obj):
            return
        if not hasattr(obj, "food"):
            return caller.msg("You can't eat that.")
        if not obj.food.can_eat(caller):
            return caller.msg("It doesn't look edible.")
        if obj.food.eaten_percentage == 1:
            return caller.msg(f"There's nothing left of the {obj.key} to eat.")
        hunger = getattr(caller, "hunger", None)
        if hunger is not None and hunger.room <= 0:
            return caller.msg("You are full; you can't eat any more just now.")

        if whole_meal:
            return start_for(self, Meal, "$You() $conj(sit) down to eat.", None, food_key=obj.key)

        message = "$You() $conj(finish) the $obj(food)." if obj.food.is_last_bite else "$You() $conj(take) a bite of the $obj(food)."
        self.send_room_message(message, mapping={"food": obj}, sound="You hear eating sounds.")
        obj.food.eat(caller)
