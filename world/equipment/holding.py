"""Holding items with grasping body parts (hands, a dog's mouth, ...)."""

from __future__ import annotations

import math

from evennia import AttributeProperty
from evennia.utils.utils import lazy_property

from world.body import GRASP
from world.equipment.commands import EquipmentCmdSet
from world.equipment.exceptions import HandsFullError, TooHeavyError
from world.utils import DisplayNameWrapper, null_func

HOLDING = "holding"
HOLDING_SLOT = "holding_slot"
SELF_MANAGED_MOVES = ("hold", "wear")


class HoldableMixin:
    """An item that can be held. Heavier items need more grasping parts."""

    def at_object_creation(self):
        super().at_object_creation()
        self.tags.add("holdable", category=HOLDING)

    def at_pre_give(self, giver, getter, **kwargs):
        """Refuse to hand over what the receiver has no free grip for."""
        if hasattr(getter, "held_items"):
            try:
                getter.held_items.choose_slots(self)
            except TooHeavyError:
                giver.msg(f"{getter.get_display_name(giver)} can't hold {self.get_display_name(giver, command_narration=True)}.")
                return False
            except HandsFullError:
                giver.msg(f"{getter.get_display_name(giver)} has no free grip for {self.get_display_name(giver, command_narration=True)}.")
                return False
        return super().at_pre_give(giver, getter, **kwargs)

    def get_display_weight(self, looker, **kwargs) -> str:
        if self.weight.total > 0 and hasattr(looker, "held_items"):
            return looker.held_items.weight_indicator(self)
        return super().get_display_weight(looker, **kwargs)

    def get_display_states(self, looker, **kwargs) -> list[str]:
        states = super().get_display_states(looker, **kwargs)
        if kwargs.get("hide_position"):
            return states
        if self.tags.has("held", category=HOLDING) and hasattr(self.location, "held_items"):
            states.append(self.location.held_items.describe(self))
        return states


class HeldItemsHandler:
    """Which items a holder holds, and with which grasping parts.

    Holding state lives on the item as tags: `held` (category `holding`) and one
    tag per grasping part used (category `holding_slot`).
    """

    def __init__(self, holder):
        self.holder = holder

    @property
    def slots(self) -> list[str]:
        """Grasping parts the holder still has, dominant one first."""
        keys = [part.key for part in self.holder.body.parts_with(GRASP)]
        dominant = self.holder.dominant_grasp
        return sorted(keys, key=lambda key: key != dominant)

    @property
    def all(self) -> list:
        return [obj for obj in self.holder.contents if obj.tags.has("held", category=HOLDING)]

    @property
    def used_slots(self) -> list[str]:
        return [slot for item in self.all for slot in self.get_slots_for(item)]

    @property
    def available_slots(self) -> list[str]:
        used = self.used_slots
        return [slot for slot in self.slots if slot not in used]

    @property
    def next_available_slot(self) -> str | None:
        available = self.available_slots
        return available[0] if available else None

    def get_slots_for(self, item) -> list[str]:
        return item.tags.get(category=HOLDING_SLOT, return_list=True)

    def resolve_slot(self, prefix: str) -> list[str]:
        """Slots matching a player shortcut: main, off, both, left, right, mouth..."""
        prefix = prefix.lower()
        slots = self.slots
        if prefix == "both":
            return slots[:2] if len(slots) >= 2 else []
        if prefix == "main":
            return slots[:1]
        if prefix == "off":
            return slots[1:2]
        return [slot for slot in slots if slot.startswith(prefix)][:1]

    def slots_needed(self, item) -> int:
        """Grasping parts needed for the item's weight and for its bulk."""
        strength = self.holder.holding_strength
        grasp_volume = self.holder.grasp_volume
        if strength <= 0 or grasp_volume <= 0:
            return math.inf
        by_weight = math.ceil(item.weight.total / strength)
        by_bulk = math.ceil(getattr(getattr(item, "volume", None), "total", 0) / grasp_volume)
        return max(1, by_weight, by_bulk)

    def can_lift(self, item) -> bool:
        return bool(self.slots) and self.slots_needed(item) <= len(self.slots)

    def choose_slots(self, item) -> list[str]:
        """Free grasping parts enough to hold `item`. Raises TooHeavyError or HandsFullError."""
        if not self.can_lift(item):
            raise TooHeavyError(item)
        needed = self.slots_needed(item)
        free = self.available_slots
        if needed > len(free):
            raise HandsFullError(item)
        return free[:needed]

    def grab(self, item) -> list[str]:
        """Take an item the holder already carries into free grasping parts."""
        slots = self.choose_slots(item)
        self.add(item, slots)
        return slots

    def is_holdable(self, item) -> bool:
        return item.tags.has("holdable", category=HOLDING)

    def is_valid_slot(self, slots: list[str]) -> bool:
        return bool(slots) and all(slot in self.slots for slot in slots)

    def is_too_heavy(self, item, slots: list[str]) -> bool:
        """Too heavy or too bulky for that many grasping parts."""
        return self.slots_needed(item) > len(slots)

    def is_already_holding(self, item, slots: list[str]) -> bool:
        return set(slots) == set(self.get_slots_for(item))

    def is_slots_available(self, item, slots: list[str]) -> bool:
        available = self.available_slots + self.get_slots_for(item)
        return all(slot in available for slot in slots)

    def can_hold(self, item, slots: list[str]) -> bool:
        return (
            self.is_valid_slot(slots)
            and item.location == self.holder
            and self.is_holdable(item)
            and not self.is_too_heavy(item, slots)
            and not self.is_already_holding(item, slots)
            and self.is_slots_available(item, slots)
        )

    def add(self, item, slots: list[str]) -> bool:
        if not self.can_hold(item, slots):
            return False
        item.tags.remove(category=HOLDING_SLOT)
        for slot in slots:
            item.tags.add(slot, category=HOLDING_SLOT)
        item.tags.add("held", category=HOLDING)
        return True

    def remove(self, item) -> bool:
        if not item or item.location != self.holder or not item.tags.has("held", category=HOLDING):
            return False
        item.tags.remove("held", category=HOLDING)
        item.tags.remove(category=HOLDING_SLOT)
        return True

    def items_held_with(self, slots: list[str]) -> list:
        return [item for item in self.all if set(self.get_slots_for(item)) & set(slots)]

    def describe(self, item) -> str:
        slots = self.get_slots_for(item)
        if len(slots) == 2 and all(slot.endswith("hand") for slot in slots):
            return "both hands"
        return " and ".join(slots)

    def weight_indicator(self, item) -> str:
        """░ fits one grasping part, ▒ needs several, █ is too heavy to hold."""
        weight = item.weight.total
        strength = self.holder.holding_strength
        if weight <= strength:
            return "░"
        if weight <= strength * max(len(self.slots), 1):
            return "▒"
        return "█"


class HolderMixin:
    """Lets a creature hold items with its grasping body parts. Requires BodyMixin."""

    holding_strength = AttributeProperty(default=10000, category=HOLDING)
    grasp_volume = AttributeProperty(default=15000, category=HOLDING)
    dominant_grasp = AttributeProperty(default="right hand", category=HOLDING)

    @lazy_property
    def held_items(self) -> HeldItemsHandler:
        return HeldItemsHandler(self)

    def load_cmdset(self):
        getattr(super(), "load_cmdset", null_func)()
        if not self.cmdset.has(EquipmentCmdSet):
            self.cmdset.add(EquipmentCmdSet, persistent=True)

    def clear_cmdset(self):
        getattr(super(), "clear_cmdset", null_func)()
        self.cmdset.remove(EquipmentCmdSet)

    def at_object_receive(self, moved_obj, source_location, move_type="move", **kwargs):
        """Whatever a creature receives ends up in its hands, or falls to the ground.

        Commands that place the item themselves (hold, wear) pass their own move_type.
        """
        super().at_object_receive(moved_obj, source_location, move_type=move_type, **kwargs)
        if move_type in SELF_MANAGED_MOVES or not self.held_items.is_holdable(moved_obj):
            return
        if moved_obj in self.held_items.all or moved_obj.tags.has("equipped", category="equipment"):
            return
        try:
            self.held_items.grab(moved_obj)
        except (HandsFullError, TooHeavyError):
            if self.location:
                moved_obj.move_to(self.location, quiet=True, move_type="drop")
                self.location.msg_contents(
                    "$Your() $obj(item) falls to the ground.",
                    from_obj=self,
                    mapping={"item": DisplayNameWrapper(moved_obj, command_narration=True)},
                )

    def at_pre_object_leave(self, obj, target_location, **kwargs):
        self.held_items.remove(obj)
        return super().at_pre_object_leave(obj, target_location, **kwargs)

    def at_body_parts_lost(self, parts):
        lost = [part.key for part in parts]
        for item in self.held_items.items_held_with(lost):
            if self.location:
                item.move_to(self.location, quiet=True)
                self.location.msg_contents(
                    "$Your() $obj(item) falls to the ground.",
                    from_obj=self,
                    mapping={"item": DisplayNameWrapper(item, command_narration=True)},
                )
        getattr(super(), "at_body_parts_lost", null_func)(parts)
