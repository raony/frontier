"""Hides, and the clothes made of them."""

from evennia import AttributeProperty

from .objects import Coat, FeetItem, HandsItem, HeadItem, Item, WearableItem

CATEGORY = "hide"


class Hide(Item):
    """An animal's skin, as big as `units` hare skins. Raw until it is tanned."""

    units = AttributeProperty(default=1, category=CATEGORY)
    tanned = AttributeProperty(default=False, category=CATEGORY)

    def tan(self) -> None:
        self.tanned = True
        self.weight.value = self.weight.value * 0.6
        self.key = f"tanned {self.key}"

    def cut_off(self, amount: int) -> None:
        """Use up part of it."""
        share = (self.units - amount) / self.units
        self.units = self.units - amount
        self.weight.value = self.weight.value * share
        self.volume.value = self.volume.value * share


class HideMittens(HandsItem):
    default_weight = 200
    default_volume = 300
    kept_when_wet = 0.5
    holds_sweat = 1.8
    insulation = AttributeProperty(default=1.3, category="equipment")


class HideHood(HeadItem):
    default_weight = 250
    default_volume = 500
    kept_when_wet = 0.5
    holds_sweat = 1.8
    insulation = AttributeProperty(default=1.2, category="equipment")


class HideBoots(FeetItem):
    default_weight = 900
    default_volume = 1800
    kept_when_wet = 0.5
    holds_sweat = 1.8
    repels = 0.4
    insulation = AttributeProperty(default=1.3, category="equipment")


class HideTrousers(WearableItem):
    pair = True
    default_weight = 1200
    default_volume = 2500
    kept_when_wet = 0.5
    holds_sweat = 1.8
    repels = 0.3
    wear_location = AttributeProperty(default="legs", category="equipment")
    insulation = AttributeProperty(default=1.2, category="equipment")


class HideCoat(Coat):
    """Fur inside: heavy, and very warm."""

    default_weight = 3000
    holds_sweat = 1.8
    insulation = AttributeProperty(default=2.0, category="equipment")
