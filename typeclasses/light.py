"""Things that burn: torches, candles, lanterns, campfires, and what lights them."""

from evennia import AttributeProperty

from typeclasses.objects import Item, Object
from world.light import LightSourceMixin
from world.physical.liquid import LiquidContainerMixin
from world.utils import DisplayNameWrapper
from world.woodwork.species import SPECIES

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
    """Feeds a campfire for `fuel_value` game seconds, depending on the kind of `wood`."""

    stackable = True
    measure = "piece"
    default_weight = 1500
    default_volume = 2000
    wood = AttributeProperty(default=None, category="wood")
    fuel_value = AttributeProperty(default=1800, category="light")

    def set_wood(self, key: str) -> None:
        """It all goes by the name of firewood; how it burns tells."""
        self.wood = key
        self.key = "firewood"
        self.fuel_value = round(1800 * SPECIES[key].burns)

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("firewood", category="light")


EMBERS_PER_FLAME = 2
MAX_EMBERS = 6 * 3600
FLAME_BRIGHTNESS = 70
FLAME_HEAT = 10.0
EMBER_BRIGHTNESS = 20
EMBER_HEAT = 6.0


class Campfire(LightSourceMixin, Object):
    """Lights and warms the place it burns in.

    When the flames have eaten the wood the fire dies down to embers, which glow
    (barely enough to see by) and warm less, but for EMBERS_PER_FLAME times as long
    as the flames burnt, up to MAX_EMBERS: a fire built up at nightfall keeps a
    sleeper warm for hours. Feeding embers brings the flames back; embers left
    alone go out.
    """

    default_fuel = 0
    brightness = AttributeProperty(default=FLAME_BRIGHTNESS, category="light")
    heat = AttributeProperty(default=FLAME_HEAT, category="temperature")
    flamed = AttributeProperty(default=0.0, category="light")

    def at_object_creation(self):
        super().at_object_creation()
        self.locks.add("get:false()")
        self.db.get_err_msg = "You'd burn your hands."

    @property
    def is_embers(self) -> bool:
        return self.tags.has("embers", category="light")

    def kindle(self, fuel: float) -> None:
        """Light it with `fuel` game seconds of wood."""
        self.stored_fuel = fuel
        self.flamed = fuel
        self.light.light()

    def at_fuel_added(self, amount: float) -> None:
        if not self.is_embers:
            self.flamed = self.flamed + amount
            return
        self.tags.remove("embers", category="light")
        self.brightness = FLAME_BRIGHTNESS
        self.heat = FLAME_HEAT
        self.light.extinguish()
        self.kindle(amount)
        if self.location:
            self.location.msg_contents("The embers catch and the fire flares up again.")

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        if self.is_embers:
            states = ["glowing embers" if state == "lit" else state for state in states]
        return states

    def at_burn_out(self):
        if self.light.fuel > 1:
            self.light._schedule_burn_out()
            return
        location = self.location
        name = DisplayNameWrapper(self, capitalize=True, command_narration=True)
        if not self.is_embers and self.flamed > 0:
            embers = min(MAX_EMBERS, EMBERS_PER_FLAME * self.flamed)
            self.tags.add("embers", category="light")
            self.brightness = EMBER_BRIGHTNESS
            self.heat = EMBER_HEAT
            self.flamed = 0.0
            self.light.extinguish()
            self.stored_fuel = embers
            self.light.light()
            if location:
                location.msg_contents("$obj(fire) dies down to glowing embers.", mapping={"fire": name})
            return
        if location:
            location.msg_contents("$obj(fire) dies down to ashes.", mapping={"fire": name})
        self.delete()
