"""Equip and unequip wearable items."""

import re

from commands.command import Command
from world.equipment.exceptions import (
    AlreadyEquippedError,
    CannotGrabError,
    CannotWearError,
    CoveredError,
    MissingBodyPartError,
)
from world.geography import proximity
from world.utils import a

MOST_ON_BACK = 2.0


class CmdEquip(Command):
    """Wear an item, or put it on an animal.

    Usage:
      equip <item>
      wear <item>
      equip <item> on <animal>

    Examples:
      wear boots
      equip saddlebags on horse
    """

    key = "equip"
    aliases = ["wear", "sling"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        parts = re.split(r"\s+on\s+", self.args.strip(), maxsplit=1)
        item_name = parts[0]
        target_name = parts[1] if len(parts) > 1 else ""

        if not item_name:
            return caller.msg("Equip what?")

        wearer = caller
        if target_name:
            wearer = caller.quiet_search(target_name, candidates=caller.location.contents)
            if not wearer:
                return caller.msg(f"You don't see {target_name}.")
            if not self.within_reach(wearer):
                return
            if not hasattr(wearer, "equipment"):
                return caller.msg(f"{self.get_display_name(wearer)} can't wear anything.")
            if wearer != caller and wearer.has_account:
                return caller.msg(f"{self.get_display_name(wearer)} can dress themselves.")

        item = caller.search_item(item_name)
        if not item:
            return caller.msg(f"You don't see {item_name}.")
        if not self.within_reach(item):
            return

        if item in wearer.equipment.all:
            return caller.msg(f"{self.wearer_phrase(wearer)} already wearing {self.get_display_name(item)}.")

        try:
            wearer.equipment.slots_for(item)
        except MissingBodyPartError:
            return caller.msg(f"You can't wear {self.get_display_name(item)} without your {item.wear_location}.")
        except CannotWearError:
            if wearer == caller:
                return caller.msg(f"You can't equip {self.get_display_name(item)}.")
            return caller.msg(f"{self.get_display_name(item)} doesn't fit {self.get_display_name(wearer)}.")

        if getattr(item, "comes_off_on_the_ground", False) and item.weight.total > MOST_ON_BACK * wearer.carry_capacity:
            return caller.msg(f"{self.get_display_name(item)} is too heavy for {'your' if wearer == caller else 'its'} back.")

        if item.location != wearer:
            if item.location != caller and not item.access(caller, "get"):
                return caller.msg(f"You can't pick up {self.get_display_name(item)}.")
            item.move_to(wearer, quiet=True, move_type="wear")

        try:
            wearer.equipment.add(item)
        except AlreadyEquippedError as err:
            return caller.msg(
                f"{self.wearer_phrase(wearer)} already wearing {self.get_display_name(err.worn)} on "
                f"{'your' if wearer == caller else 'its'} {err.worn.wear_location}."
            )
        except CoveredError as err:
            return caller.msg(
                f"{self.get_display_name(err.over)} is in the way. Take it off first to put "
                f"{self.get_display_name(item)} on underneath."
            )

        if wearer == caller:
            self.send_room_message("$You() $conj(equip) $obj(item).", mapping={"item": item})
        else:
            self.send_room_message("$You() $conj(put) $obj(item) on $obj(wearer).", mapping={"item": item, "wearer": wearer})

    def wearer_phrase(self, wearer):
        return "You are" if wearer == self.caller else f"{self.get_display_name(wearer)} is"


class CmdUnequip(Command):
    """Take off a worn item, yours or an animal's. It ends up in your hand.

    Usage:
      unequip <item>
      remove <item>
      unequip <item> from <animal>

    Examples:
      remove hat
      unequip saddlebags from horse
    """

    key = "unequip"
    aliases = ["remove"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        parts = re.split(r"\s+from\s+", self.args.strip(), maxsplit=1)
        item_name = parts[0]
        target_name = parts[1] if len(parts) > 1 else ""

        if not item_name:
            return caller.msg("Unequip what?")

        wearer = caller
        if target_name:
            wearer = caller.quiet_search(target_name, candidates=caller.location.contents)
            if not wearer:
                return caller.msg(f"You don't see {target_name}.")
            if not self.within_reach(wearer):
                return
            if not hasattr(wearer, "equipment"):
                return caller.msg(f"{self.get_display_name(wearer)} isn't wearing anything.")
            if wearer != caller and wearer.has_account:
                return caller.msg(f"{self.get_display_name(wearer)} can undress themselves.")

        item = caller.quiet_search(item_name, candidates=wearer.equipment.all)
        if not item:
            if wearer == caller:
                return caller.msg(f"You are not wearing {item_name}.")
            return caller.msg(f"{self.get_display_name(wearer)} is not wearing {item_name}.")

        over = wearer.equipment.covering(item)
        if over:
            return caller.msg(f"{self.get_display_name(over)} is over it. Take that off first.")
        try:
            slots = caller.held_items.choose_slots(item)
        except CannotGrabError:
            if getattr(item, "comes_off_on_the_ground", False):
                return self.set_down(wearer, item)
            return caller.msg(f"You need a free hand to take off {self.get_display_name(item)}.")

        wearer.equipment.remove(item)
        if wearer != caller:
            item.move_to(caller, quiet=True, move_type="hold")
        caller.held_items.add(item, slots)

        if wearer == caller:
            self.send_room_message("$You() $conj(take) off $obj(item).", mapping={"item": item})
        else:
            self.send_room_message(
                "$You() $conj(take) $obj(item) off $obj(wearer).", mapping={"item": item, "wearer": wearer}
            )

    def set_down(self, wearer, item) -> None:
        """A load too big for the hands goes straight from the back to the ground."""
        wearer.equipment.remove(item)
        item.move_to(self.caller.location, quiet=True, move_type="drop")
        if proximity.uses_spots(self.caller.location):
            proximity.join([item], self.caller)
        self.send_room_message("$You() $conj(set) down $obj(item).", mapping={"item": a(item)})
