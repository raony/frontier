from commands.command import Command
from world.equipment.exceptions import HandsFullError, TooHeavyError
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
        if not self.within_reach(item):
            return

        if not held_items.is_holdable(item):
            return caller.msg(f"You can't hold {self.get_display_name(item)}.")

        if not slot_keys:
            slot_keys = held_items.get_slots_for(item)
        if not slot_keys:
            try:
                slot_keys = held_items.choose_slots(item)
            except TooHeavyError:
                return caller.msg(f"{self.get_display_name(item)} is too heavy for you to hold.")
            except HandsFullError:
                return caller.msg("You have no free hands.")

        if held_items.is_too_heavy(item, slot_keys):
            return caller.msg(f"{self.get_display_name(item)} is too heavy for you to hold.")

        if held_items.is_already_holding(item, slot_keys):
            return caller.msg(f"You are already holding {self.get_display_name(item)}.")

        if not held_items.is_slots_available(item, slot_keys):
            return caller.msg("You don't have enough free hands.")

        over = caller.equipment.covering(item) if hasattr(caller, "equipment") and item in caller.equipment.all else None
        if over:
            return caller.msg(f"{self.get_display_name(over)} is over it. Take that off first.")

        if item.location != caller:
            if not item.access(caller, "get"):
                return caller.msg(f"You can't pick up {self.get_display_name(item)}.")
            item.move_to(caller, quiet=True, move_type="hold")

        if hasattr(caller, "equipment"):
            caller.equipment.remove(item)

        if not held_items.add(item, slot_keys):
            return caller.msg(f"You can't hold {self.get_display_name(item)}.")

        grip = held_items.describe(item)
        where = f"with {grip}" if grip == "both hands" else f"in $obj(own) {grip}"
        self.send_room_message(
            f"$You() $conj(hold) $obj(item) {where}.", mapping={"item": item, "own": Possessive(caller)}
        )
