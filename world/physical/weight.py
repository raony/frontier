"""Weight of objects, in grams."""

from evennia.utils.utils import lazy_property

CATEGORY = "physical"


class WeightHandler:
    """An object's own weight (`value`) and its weight with everything inside (`total`)."""

    def __init__(self, obj):
        self.obj = obj

    @property
    def value(self):
        return self.obj.attributes.get("weight", default=0, category=CATEGORY)

    @value.setter
    def value(self, value):
        self.obj.attributes.add("weight", value, category=CATEGORY)

    @property
    def total(self):
        return self.value + sum(item.weight.total for item in self.obj.contents if hasattr(item, "weight"))

    def decrease(self, proportion):
        self.value -= self.value * proportion

    def increase(self, proportion):
        self.value += self.value * proportion


class WeightMixin:
    default_weight = 0

    @lazy_property
    def weight(self):
        return WeightHandler(self)

    def at_object_creation(self):
        super().at_object_creation()
        self.weight.value = self.default_weight
