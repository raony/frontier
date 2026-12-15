"""Things that burn: torches, candles, lanterns, campfires, and what lights them."""

from evennia import AttributeProperty

from typeclasses.objects import Item, Object
from world.light import LightSourceMixin
from world.physical.liquid import LiquidContainerMixin
from world.utils import DisplayNameWrapper

OIL_SECONDS_PER_GRAM = 60


class Torch(LightSourceMixin, Item):
    """Bright, burns for about two game hours."""

    default_weight = 500
    default_volume = 800
    default_fuel = 7200
    brightness = AttributeProperty(default=60, category="light")


class Candle(LightSourceMixin, Item):
    """Barely enough to see by, but burns for a long time."""

    default_weight = 100
    default_volume = 100
    default_fuel = 6 * 3600
    brightness = AttributeProperty(default=25, category="light")


class Tinderbox(Item):
    """Flint, steel and tinder: lights fires."""

    default_weight = 200
    default_volume = 200

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("firestarter", category="light")


class Lantern(LightSourceMixin, LiquidContainerMixin, Item):
    """Burns lamp oil: one game minute per gram. Refill it with `fill lantern = <oil>`."""

    default_weight = 700
    default_volume = 1500
    default_fuel = 0
    accepted_liquids = ("oil",)
    liquid_capacity = AttributeProperty(default=250, category="physical")
    brightness = AttributeProperty(default=50, category="light")

    @property
    def stored_fuel(self) -> float:
        return self.liquid_amount * OIL_SECONDS_PER_GRAM

    @stored_fuel.setter
    def stored_fuel(self, value: float) -> None:
        oil = self.liquid_of("oil")
        if not oil:
            return
        grams = max(0.0, value) / OIL_SECONDS_PER_GRAM
        if grams < 1:
            oil.delete()
        else:
            oil.weight.value = grams


class Firewood(Item):
    """Feeds a campfire for `fuel_value` game seconds."""

    default_weight = 1500
    default_volume = 2000
    fuel_value = AttributeProperty(default=1800, category="light")

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("firewood", category="light")


class Campfire(LightSourceMixin, Object):
    """Lights the place it burns in; dies down to nothing when the wood is gone."""

    default_fuel = 0
    brightness = AttributeProperty(default=70, category="light")
    heat = AttributeProperty(default=10.0, category="temperature")

    def at_object_creation(self):
        super().at_object_creation()
        self.locks.add("get:false()")
        self.db.get_err_msg = "You'd burn your hands."

    def at_burn_out(self):
        if self.light.fuel > 1:
            self.light._schedule_burn_out()
            return
        location = self.location
        if location:
            location.msg_contents(
                "$obj(fire) dies down to ashes.",
                mapping={"fire": DisplayNameWrapper(self, capitalize=True, command_narration=True)},
            )
        self.delete()
