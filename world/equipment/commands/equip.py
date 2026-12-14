"""Equip and unequip wearable items."""

from commands.command import Command
from world.equipment.exceptions import (
    AlreadyEquippedError,
    CannotGrabError,
    CannotWearError,
    MissingBodyPartError,
)


class CmdEquip(Command):
    """Wear an item in its equipment slot.

    Usage:
      equip <item>
      wear <item>

    Examples:
      equip hat
      wear boots
    """

    key = "equip"
    aliases = ["wear"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        item_name = self.lhs

        if not item_name:
            return caller.msg("Equip what?")

        item = caller.search_item(item_name)
        if not item:
            return caller.msg(f"You don't see {item_name}.")

        if item in caller.equipment.all:
            return caller.msg(f"You are already wearing {self.get_display_name(item)}.")

        try:
            caller.equipment.slots_for(item)
        except MissingBodyPartError:
            return caller.msg(f"You can't wear {self.get_display_name(item)} without your {item.wear_location}.")
        except CannotWearError:
            return caller.msg(f"You can't equip {self.get_display_name(item)}.")

        if item.location != caller:
            if not item.access(caller, "get"):
                return caller.msg(f"You can't pick up {self.get_display_name(item)}.")
            item.move_to(caller, quiet=True, move_type="wear")

        try:
            caller.equipment.add(item)
        except AlreadyEquippedError as err:
            return caller.msg(
                f"You are already wearing {self.get_display_name(err.worn)} on your {err.worn.wear_location}."
            )

        self.send_room_message("$You() $conj(equip) $obj(item).", mapping={"item": item})


class CmdUnequip(Command):
    """Take off a worn item. It ends up in your hand.

    Usage:
      unequip <item>
      remove <item>

    Examples:
      unequip hat
    """

    key = "unequip"
    aliases = ["remove"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        item_name = self.lhs

        if not item_name:
            return caller.msg("Unequip what?")

        item = caller.search_item(item_name, search_location=False)
        if not item or item not in caller.equipment.all:
            return caller.msg(f"You are not wearing {item_name}.")

        try:
            slots = caller.held_items.choose_slots(item)
        except CannotGrabError:
            return caller.msg(f"You need a free hand to take off {self.get_display_name(item)}.")

        caller.equipment.remove(item)
        caller.held_items.add(item, slots)
        self.send_room_message("$You() $conj(take) off $obj(item).", mapping={"item": item})
