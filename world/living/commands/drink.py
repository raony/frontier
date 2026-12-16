from commands.command import Command
from world.physical.liquid import Liquid, LiquidContainer
from world.utils import Possessive


class CmdDrink(Command):
    """Drink from a water source or a container you can reach.

    Usage:
      drink <source>

    You drink until your thirst is quenched or your stomach can take no
    more (about a litre). The body takes in under a litre an hour, so after
    a long time without water you feel better at once but recover over
    hours: drink a little and often.
    """

    key = "drink"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        target = self.lhs

        if not target:
            return caller.msg("What do you want to drink from?")

        obj = caller.search_item(target)
        if not obj:
            return caller.msg(f"You don't see {target}.")
        if not self.within_reach(obj):
            return

        if not obj.is_typeclass(LiquidContainer, exact=False) and not obj.is_typeclass(Liquid, exact=False):
            return caller.msg(f"You can't drink from {self.get_display_name(obj)}.")

        liquid = None
        if obj.is_typeclass(LiquidContainer, exact=False):
            liquid = obj.liquid
            if not liquid:
                return caller.msg(f"{self.get_display_name(obj)} is empty.")
        else:
            liquid = obj

        if not liquid.is_typeclass(Liquid, exact=False):
            return caller.msg(f"You can't drink {self.get_display_name(liquid)}.")

        if not getattr(liquid, 'potable', True):
            return caller.msg(f"{self.get_display_name(liquid)} is not safe to drink.")

        thirst = caller.thirst
        if thirst.wanted <= 0:
            return caller.msg("You aren't thirsty.")
        if thirst.room <= 0:
            return caller.msg("Your stomach is full of water; you can't drink any more just now.")
        if liquid.weight.value <= 0:
            return caller.msg(f"There's no {liquid.type} left to drink.")

        needed = min(thirst.wanted, thirst.room)
        ran_out = liquid.weight.value <= needed
        caller.drink(liquid.drain(min(liquid.weight.value, needed)))

        if ran_out and obj != liquid:
            message = "$You() $conj(drink) $obj(container) dry."
        elif thirst.wanted > 0:
            message = "$You() $conj(drink) from $obj(container) until $obj(own) stomach can take no more."
        else:
            message = "$You() $conj(drink) from $obj(container) until $obj(own) thirst is quenched."
        self.send_room_message(
            message,
            mapping={"container": obj, "own": Possessive(caller)},
            sound="You hear drinking sounds.",
        )
        if caller.thirst.level > 0:
            caller.msg("You are still thirsty.")
