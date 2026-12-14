"""Equip and unequip wearable items."""

from commands.command import Command
from world.equipment.exceptions import AlreadyEquippedError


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

        if not item.tags.has("equipable", category="equipment"):
            return caller.msg(f"You can't equip {self.get_display_name(item)}.")

        if item in caller.equipment.all:
            return caller.msg(f"You are already wearing {self.get_display_name(item)}.")

        slot = item.default_slot_name
        worn = caller.equipment.get_item_in_slot(slot)
        if worn:
            return caller.msg(f"You are already wearing {self.get_display_name(worn)} on your {slot}.")

        if item.location != caller:
            if not item.access(caller, "get"):
                return caller.msg(f"You can't pick up {self.get_display_name(item)}.")
            item.move_to(caller, quiet=True)

        try:
            caller.equipment.add(item)
        except AlreadyEquippedError:
            return caller.msg(f"Your {slot} is already covered.")

        self.send_room_message("$You() $conj(equip) $obj(item).", mapping={"item": item})


class CmdUnequip(Command):
    """Take off a worn item.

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

        caller.equipment.remove(item)
        self.send_room_message("$You() $conj(take) off $obj(item).", mapping={"item": item})
