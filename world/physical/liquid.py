from evennia import AttributeProperty, create_object
from evennia.utils.utils import lazy_property
from typeclasses.objects import Item, Object
from world.physical.volume import VolumeHandler


class LiquidVolumeHandler(VolumeHandler):
    """A liquid takes up one millilitre per gram."""

    @property
    def value(self):
        return self.obj.weight.value

    @value.setter
    def value(self, value):
        pass


CLEAN, MURKY = 0.0, 0.15


class Liquid(Object):
    """Some amount of a liquid; its weight is its amount. Subclasses set `type`. `taint` is
    the chance that drinking a litre of it makes you sick; boiling takes it away."""

    taint = AttributeProperty(default=CLEAN, category="physical")

    type = AttributeProperty(default="liquid", category="physical")
    potable = AttributeProperty(default=False, category="physical")

    @lazy_property
    def volume(self):
        return LiquidVolumeHandler(self)

    def at_object_creation(self):
        super().at_object_creation()
        self.locks.add("get:false()")

    def get_display_name(self, looker, **kwargs):
        if kwargs.get("command_narration"):
            return super().get_display_name(looker, **kwargs)
        if self.location.is_typeclass("typeclasses.rooms.Room", exact=False):
            if self.weight.value < 1000:
                return f"a drop of {self.type}"
            if self.weight.value < 10000:
                return f"a puddle of {self.type}"
            return f"there is {self.type} everywhere"
        return super().get_display_name(looker, **kwargs)

    def get_numbered_name(self, count, looker, **kwargs):
        kwargs["no_article"] = True
        return super().get_numbered_name(count, looker, **kwargs)

    def drain(self, amount):
        if amount >= self.weight.value:
            return self
        else:
            drained = self.copy(new_key=self.key, new_location=self.location)
            drained.weight.value = amount
            self.weight.value -= amount
            return drained

    @property
    def is_murky(self) -> bool:
        return self.taint >= MURKY

    def get_display_desc(self, looker, **kwargs):
        desc = super().get_display_desc(looker, **kwargs)
        return f"{desc} It is murky and smells of mud; better boil it before drinking." if self.is_murky else desc

    def mix(self, liquid):
        mine, other = self.weight.value, liquid.weight.value
        if mine + other > 0:
            self.taint = (self.taint * mine + liquid.taint * other) / (mine + other)
        self.weight.value += other
        liquid.delete()


class Water(Liquid):
    type = AttributeProperty(default="water", category="physical")
    potable = AttributeProperty(default=True, category="physical")


class WaterSource(Water):
    """Running or standing fresh water out in the land: drinking from it or filling
    from it never runs it dry. How clean it is goes by what it is called unless set."""

    TAINTS = {"pool": 0.25, "creek": 0.006, "brook": 0.005, "stream": 0.003, "ford": 0.01, "river": 0.01}

    @property
    def taint(self) -> float:
        stored = self.attributes.get("taint", category="physical")
        if stored is not None:
            return stored
        return next((taint for word, taint in self.TAINTS.items() if word in self.key.lower()), CLEAN)

    @taint.setter
    def taint(self, value: float) -> None:
        self.attributes.add("taint", value, category="physical")

    def at_object_creation(self):
        super().at_object_creation()
        self.weight.value = 1000000
        self.locks.add("get:false()")

    def get_display_name(self, looker, **kwargs):
        return Object.get_display_name(self, looker, **kwargs)

    def drain(self, amount):
        from evennia import create_object

        drawn = create_object(Water, key=self.type, location=None)
        drawn.weight.value = amount
        drawn.taint = self.taint
        return drawn


class Oil(Liquid):
    """Lamp oil: burns in lanterns, not fit to drink."""

    type = AttributeProperty(default="oil", category="physical")

class LiquidContainerMixin:
    accepted_liquids: tuple[str, ...] | None = None

    @property
    def liquid_capacity(self):
        return float('inf')

    def accepts(self, liquid) -> bool:
        """Only liquids of the kind it is made for, and never two kinds mixed."""
        if self.accepted_liquids is not None and liquid.type not in self.accepted_liquids:
            return False
        return self.liquid is None or self.liquid.type == liquid.type

    @property
    def liquid_amount(self):
        return self.liquid.weight.value if self.liquid else 0

    @property
    def is_full(self):
        return self.liquid_amount >= self.liquid_capacity

    def fill(self, source):
        if source is None or not source.is_typeclass(Liquid, exact=False) or not self.accepts(source):
            return False

        amount = min(source.weight.value, self.liquid_capacity - self.liquid_amount)

        transferred = source.drain(amount)

        same = self.liquid_of(source.type)
        if same and same != transferred:
            same.mix(transferred)
        else:
            transferred.move_to(self, quiet=True)

        return True

    def liquid_of(self, liquid_type):
        return next(
            (content for content in self.contents if content.is_typeclass(Liquid, exact=False) and content.type == liquid_type),
            None,
        )

    @property
    def liquid(self):
        for content in self.contents:
            if content.is_typeclass(Liquid, exact=False):
                return content
        return None

class LiquidContainer(LiquidContainerMixin, Item):
    """A vessel. A `heatproof` one can stand on a fire."""

    heatproof = False
    liquid_capacity = AttributeProperty(default=1000, category="physical")

    def get_display_name(self, looker, **kwargs):
        name = super().get_display_name(looker, **kwargs)
        if kwargs.get("command_narration"):
            return name
        if self.location == looker:
            return f"{self.fill_state} {name}"
        return name

    def get_display_desc(self, looker, **kwargs):
        desc = super().get_display_desc(looker, **kwargs)
        if self.liquid and self.liquid.is_murky:
            return f"{desc} The {self.liquid.type} in it is murky."
        return desc

    @property
    def fill_state(self):
        if self.liquid_amount == 0:
            return "empty"
        if self.liquid_amount < self.liquid_capacity * 0.15:
            return "almost empty"
        if self.liquid_amount < self.liquid_capacity * 0.375:
            return "1/4 full"
        if self.liquid_amount < self.liquid_capacity * 0.625:
            return "1/2 full"
        if self.liquid_amount < self.liquid_capacity * 0.875:
            return "3/4 full"
        if self.liquid_amount < self.liquid_capacity:
            return "almost full"
        return "full"


class Waterskin(LiquidContainer):
    """A leather water bottle; it can hang from a belt."""

    default_weight = 200
    default_volume = 300

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("attachable", category="equipment")


class ClayPot(LiquidContainer):
    """A fired clay pot: holds two litres and stands the fire."""

    heatproof = True
    default_weight = 900
    default_volume = 2500
    liquid_capacity = AttributeProperty(default=2000, category="physical")
