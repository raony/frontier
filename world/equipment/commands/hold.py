from commands.command import Command
from world.utils import Possessive


class CmdHold(Command):
    """Hold an item with your hands (or whatever you grasp with).

    Usage:
      hold <item>
      hold/<part> <item>

    Parts can be abbreviated: left, right, main (dominant), off, both.

    Examples:
      hold torch
      hold/left shield
      hold/both log
    """

    key = "hold"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        item_key = self.lhs
        held_items = caller.held_items

        if not item_key:
            return caller.msg("Hold what?")

        if not held_items.slots:
            return caller.msg("You have nothing to hold things with.")

        slot_keys = []
        if self.switches:
            slot_keys = held_items.resolve_slot(self.switches[0])
            if not slot_keys:
                return caller.msg(f"You can't hold anything with '{self.switches[0]}'.")

        item = caller.search_item(item_key)
        if not item:
            return caller.msg(f"You can't find {item_key}.")

        if not held_items.is_holdable(item):
            return caller.msg(f"You can't hold {self.get_display_name(item)}.")

        if not slot_keys:
            current_slots = held_items.get_slots_for(item)
            if current_slots:
                slot_keys = current_slots[:1]
            elif held_items.next_available_slot:
                slot_keys = [held_items.next_available_slot]
            else:
                return caller.msg("You have no free hands.")

        if held_items.is_too_heavy(item, slot_keys):
            return caller.msg(f"{self.get_display_name(item)} is too heavy for you to hold.")

        if held_items.is_already_holding(item, slot_keys):
            return caller.msg(f"You are already holding {self.get_display_name(item)}.")

        if not held_items.is_slots_available(item, slot_keys):
            return caller.msg("You don't have enough free hands.")

        if item.location != caller:
            if not item.access(caller, "get"):
                return caller.msg(f"You can't pick up {self.get_display_name(item)}.")
            item.move_to(caller, quiet=True)

        if hasattr(caller, "equipment"):
            caller.equipment.remove(item)

        if not held_items.add(item, slot_keys):
            return caller.msg(f"You can't hold {self.get_display_name(item)}.")

        grip = held_items.describe(item)
        where = f"with {grip}" if grip == "both hands" else f"in $obj(own) {grip}"
        self.send_room_message(
            f"$You() $conj(hold) $obj(item) {where}.", mapping={"item": item, "own": Possessive(caller)}
        )
