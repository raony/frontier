"""Wearing items on body parts."""

from __future__ import annotations

from evennia import AttributeProperty
from evennia.utils.utils import lazy_property

from world.temperature.wetness import SoakableMixin
from world.utils import null_func

from .exceptions import AlreadyEquippedError, CannotWearError, CoveredError, MissingBodyPartError, NotInInventoryError

EQUIPMENT = "equipment"
EQUIPMENT_SLOT = "equipment_slot"
LAYERS = ("base", "mid", "outer")


def describe_warmth(insulation: float) -> str:
    if insulation >= 1.2:
        return "It looks very warm."
    if insulation >= 0.5:
        return "It looks warm."
    if insulation >= 0.2:
        return "It would keep the chill off."
    return ""


class WearableMixin(SoakableMixin):
    """An item worn at a wear location (head, feet, ...) of a body plan.

    `wear_layer` is base (next to the skin), mid or outer: one item per layer
    on each slot, put on from the inside out and taken off from the outside in.
    `insulation` is how warm the item keeps the parts it covers, in clo.
    """

    wear_location = AttributeProperty(default=None, category=EQUIPMENT)
    wear_layer = AttributeProperty(default="outer", category=EQUIPMENT)
    insulation = AttributeProperty(default=0.0, category=EQUIPMENT)

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("wearable", category=EQUIPMENT)

    def get_display_desc(self, looker, **kwargs):
        desc = super().get_display_desc(looker, **kwargs)
        warmth = describe_warmth(self.insulation or 0.0)
        return f"{desc} {warmth}" if warmth else desc

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        if self.tags.has("equipped", category=EQUIPMENT) and not kwargs.get("hide_position"):
            states.append(self.wear_location)
        return states


class EquipmentHandler:
    """Which items a wearer wears, and on which wear slots.

    Wear state lives on the item as tags: `equipped` (category `equipment`) and
    one tag per covered slot (category `equipment_slot`).
    """

    def __init__(self, wearer):
        self.wearer = wearer

    @property
    def slots(self) -> list[str]:
        return self.wearer.body.wear_slots

    @property
    def all(self) -> list:
        return [obj for obj in self.wearer.contents if obj.tags.has("equipped", category=EQUIPMENT)]

    def get_slots_for(self, item) -> list[str]:
        return item.tags.get(category=EQUIPMENT_SLOT, return_list=True)

    def get_items_in_slots(self, slots) -> list:
        return [item for item in self.all if set(self.get_slots_for(item)) & set(slots)]

    @staticmethod
    def layer_of(item) -> int:
        layer = getattr(item, "wear_layer", None) or "outer"
        return LAYERS.index(layer) if layer in LAYERS else len(LAYERS) - 1

    def covering(self, item, slots=None) -> object | None:
        """A worn item on a higher layer over any of `item`'s slots, if any."""
        slots = slots if slots is not None else self.get_slots_for(item)
        layer = self.layer_of(item)
        return next(
            (worn for worn in self.get_items_in_slots(slots) if worn != item and self.layer_of(worn) > layer),
            None,
        )

    def slots_for(self, item) -> tuple[str, ...]:
        """The wear slots `item` would cover on this wearer. Raises CannotWearError."""
        if not item.tags.has("wearable", category=EQUIPMENT):
            raise CannotWearError("not wearable")
        slots = self.wearer.body.wear_location_slots(item.wear_location or "")
        if not slots:
            raise CannotWearError("no such wear location")
        if any(slot not in self.slots for slot in slots):
            raise MissingBodyPartError(item.wear_location)
        return slots

    def add(self, item) -> bool:
        if item.location != self.wearer:
            raise NotInInventoryError
        slots = self.slots_for(item)
        if item in self.all:
            return False
        layer = self.layer_of(item)
        clash = next((worn for worn in self.get_items_in_slots(slots) if self.layer_of(worn) == layer), None)
        if clash:
            raise AlreadyEquippedError(clash)
        over = self.covering(item, slots)
        if over:
            raise CoveredError(over)
        if hasattr(self.wearer, "held_items"):
            self.wearer.held_items.remove(item)
        for slot in slots:
            item.tags.add(slot, category=EQUIPMENT_SLOT)
        item.tags.add("equipped", category=EQUIPMENT)
        return True

    def remove(self, item, force=False) -> bool:
        """Take `item` off. Raises CoveredError if an outer layer is over it, unless `force`."""
        if not item or item.location != self.wearer or item not in self.all:
            return False
        if not force:
            over = self.covering(item)
            if over:
                raise CoveredError(over)
        item.tags.remove(category=EQUIPMENT_SLOT)
        item.tags.remove("equipped", category=EQUIPMENT)
        return True


class WearerMixin:
    """Lets a creature wear items on its body's wear slots. Requires BodyMixin."""

    @lazy_property
    def equipment(self) -> EquipmentHandler:
        return EquipmentHandler(self)

    def at_pre_object_leave(self, obj, target_location, **kwargs):
        self.equipment.remove(obj, force=True)
        return super().at_pre_object_leave(obj, target_location, **kwargs)

    def at_body_parts_lost(self, parts):
        lost_slots = [slot for part in parts for slot in part.wear_slots]
        for item in self.equipment.get_items_in_slots(lost_slots):
            self.equipment.remove(item, force=True)
            self.msg(f"{item.get_display_name(self, command_narration=True)} no longer fits you.")
            self.at_object_receive(item, self, move_type="unwear")
        getattr(super(), "at_body_parts_lost", null_func)(parts)
