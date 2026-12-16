"""Picking things up, putting them in containers and dropping them.

Creatures have no loose inventory: everything they carry is held, worn, or
inside a carried container.
"""

import re

from commands.command import Command
from world.equipment.exceptions import HandsFullError, TooHeavyError
from world.physical.container import is_container
from world.utils import DisplayNameWrapper


def is_worn(item) -> bool:
    return item.tags.has("equipped", category="equipment")


def contains(outer, inner) -> bool:
    """True if `inner` is `outer` or sits somewhere inside it."""
    location = inner
    while location:
        if location == outer:
            return True
        location = location.location
    return False


def carried_containers(carrier) -> list:
    """Containers the carrier holds or wears, then the containers inside them."""
    found = []
    pending = [obj for obj in carrier.contents if is_container(obj)]
    while pending:
        container = pending.pop(0)
        found.append(container)
        pending.extend(obj for obj in container.contents if is_container(obj))
    return found


def find_container(caller, name):
    """A container the caller can reach: carried, in the room, or worn by an animal here."""
    found = caller.search_item(name)
    if found:
        return found
    for creature in caller.location.contents:
        if creature != caller and hasattr(creature, "equipment") and not creature.has_account:
            found = caller.quiet_search(name, candidates=creature.equipment.all)
            if found:
                return found
    return None


def with_weight(item):
    return DisplayNameWrapper(item, article=True, hide_states=True)


class CarryCommand(Command):
    def grab_slots(self, item):
        """Slots to take `item` with, or None after telling the caller why not."""
        caller = self.caller
        if not caller.held_items.slots:
            caller.msg("You have nothing to hold things with.")
            return None
        try:
            return caller.held_items.choose_slots(item)
        except TooHeavyError:
            caller.msg(f"{self.get_display_name(item)} is too heavy for you to lift.")
        except HandsFullError:
            caller.msg("Your hands are full.")
        return None

    def take_in_hand(self, item, slots) -> bool:
        if not item.move_to(self.caller, quiet=True, move_type="hold"):
            return False
        self.caller.held_items.add(item, slots)
        return True

    def find_carried(self, name):
        """Something the caller holds, wears or has packed in a carried container."""
        return self.caller.search_item(name, search_location=False)

    def ready_in_hand(self, item, allow_floor=False) -> bool:
        """Get `item` into the caller's hands, taking it out of a container (or off the
        floor, if allowed) first. Tells the caller why not and returns False on failure."""
        caller = self.caller
        if item in caller.held_items.all:
            return True
        if is_worn(item) and item.location == caller:
            caller.msg(f"You are wearing {self.get_display_name(item)}. Take it off first.")
            return False

        source = item.location
        on_floor = source == caller.location
        if not on_floor and not contains(caller, item):
            caller.msg(f"You don't have {self.get_display_name(item)}.")
            return False
        if on_floor and not allow_floor:
            caller.msg(f"You aren't carrying {self.get_display_name(item)}.")
            return False
        if on_floor and not self.within_reach(item):
            return False
        if on_floor and not item.access(caller, "get"):
            caller.msg(item.db.get_err_msg or f"You can't pick up {self.get_display_name(item)}.")
            return False

        slots = self.grab_slots(item)
        if not slots or not self.take_in_hand(item, slots):
            return False
        if on_floor:
            self.send_room_message("$You() $conj(pick) up $obj(item).", mapping={"item": with_weight(item)})
        elif source != caller:
            self.send_room_message(
                "$You() $conj(take) $obj(item) out of $obj(container).",
                mapping={"item": with_weight(item), "container": source},
            )
        return True

    def explain_full(self, container, item):
        if getattr(container, "attaches_only", False) and not item.tags.has("attachable", category="equipment"):
            return f"You can't attach {self.get_display_name(item)} to {self.get_display_name(container)}."
        if container.is_locked():
            return f"{self.get_display_name(container)} is locked."
        if container.is_too_big(item):
            return f"{self.get_display_name(item)} is too big for {self.get_display_name(container)}."
        if container.is_full(item):
            return f"{self.get_display_name(container)} is full."
        if container.is_too_heavy(item):
            return f"{self.get_display_name(item)} is too heavy for {self.get_display_name(container)}."
        return f"{self.get_display_name(item)} doesn't fit in {self.get_display_name(container)}."


class CmdGet(CarryCommand):
    """Pick something up with your hands.

    Usage:
      get <item>
      get <item> from <container>

    You need free hands: put things away or drop them first.
    """

    key = "get"
    aliases = ["grab", "take"]
    locks = "cmd:all()"
    arg_regex = r"\s|$"

    def func(self):
        caller = self.caller
        parts = re.split(r"\s+from\s+", self.args.strip(), maxsplit=1)
        item_name = parts[0]
        container_name = parts[1] if len(parts) > 1 else ""

        if not item_name:
            return caller.msg("Get what?")

        container = None
        if container_name:
            container = find_container(caller, container_name)
            if not container:
                return caller.msg(f"You don't see {container_name}.")
            if not is_container(container):
                return caller.msg(f"{self.get_display_name(container)} is not a container.")
            if not self.within_reach(container):
                return
            item = caller.quiet_search(item_name, candidates=container.contents)
            if not item:
                return caller.msg(f"There is no {item_name} in {self.get_display_name(container)}.")
        else:
            item = caller.quiet_search(item_name, candidates=caller.location.contents)
            if not item:
                if caller.quiet_search(item_name, candidates=caller.contents):
                    return caller.msg(f"You already have {item_name}.")
                return caller.msg(f"You don't see {item_name}.")

        if item == caller:
            return caller.msg("You can't get yourself.")
        if not self.within_reach(item):
            return
        if not item.access(caller, "get") or not caller.held_items.is_holdable(item):
            return caller.msg(item.db.get_err_msg or f"You can't pick up {self.get_display_name(item)}.")
        if not item.at_pre_get(caller):
            return

        slots = self.grab_slots(item)
        if not slots or not self.take_in_hand(item, slots):
            return
        item.at_get(caller)

        if container:
            self.send_room_message(
                "$You() $conj(take) $obj(item) out of $obj(container).",
                mapping={"item": with_weight(item), "container": container},
            )
        else:
            self.send_room_message("$You() $conj(pick) up $obj(item).", mapping={"item": with_weight(item)})


class CmdDrop(CarryCommand):
    """Drop something you are holding.

    Usage:
      drop <item>
    """

    key = "drop"
    locks = "cmd:all()"
    arg_regex = r"\s|$"

    def func(self):
        caller = self.caller
        item_name = self.args.strip()

        if not item_name:
            return caller.msg("Drop what?")

        item = self.find_carried(item_name)
        if not item:
            return caller.msg(f"You aren't carrying {item_name}.")
        if not self.ready_in_hand(item):
            return
        if not item.at_pre_drop(caller):
            return
        if not item.move_to(caller.location, quiet=True, move_type="drop"):
            return caller.msg(f"You can't drop {self.get_display_name(item)}.")
        item.at_drop(caller)
        self.send_room_message("$You() $conj(drop) $obj(item).", mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True)})


class CmdPut(CarryCommand):
    """Put something into a container.

    Usage:
      put <item> in <container>
      put <item>
      store <item>

    Without a container, the item goes into the first carried container
    with room for it.
    """

    key = "put"
    aliases = ["store"]
    locks = "cmd:all()"
    arg_regex = r"\s|$"
    put_message = "$You() $conj(put) $obj(item) in $obj(container)."

    def func(self):
        caller = self.caller
        parts = re.split(r"\s+(?:in|into)\s+|\s*=\s*", self.args.strip(), maxsplit=1)
        item_name = parts[0]
        container_name = parts[1] if len(parts) > 1 else ""

        if not item_name:
            return caller.msg("Put what?")

        item = caller.search_item(item_name)
        if not item:
            return caller.msg(f"You don't see {item_name}.")
        if not self.within_reach(item):
            return
        if is_worn(item):
            return caller.msg(f"You are wearing {self.get_display_name(item)}. Take it off first.")

        if container_name:
            container = find_container(caller, container_name)
            if not container:
                return caller.msg(f"You don't see {container_name}.")
            if not is_container(container):
                return caller.msg(f"{self.get_display_name(container)} is not a container.")
            if not self.within_reach(container):
                return
            if contains(item, container):
                return caller.msg(f"You can't put {self.get_display_name(item)} inside itself.")
            if item.location == container:
                return caller.msg(f"{self.get_display_name(item)} is already in {self.get_display_name(container)}.")
            if not container.can_hold_item(item):
                return caller.msg(self.explain_full(container, item))
        else:
            container = next(
                (
                    candidate
                    for candidate in carried_containers(caller)
                    if not contains(item, candidate) and item.location != candidate and candidate.can_hold_item(item)
                ),
                None,
            )
            if not container:
                return caller.msg(f"You have nowhere to put {self.get_display_name(item)}.")

        if item.location != caller:
            if not item.access(caller, "get"):
                return caller.msg(f"You can't pick up {self.get_display_name(item)}.")
            if not self.grab_slots(item):
                return

        if not item.move_to(container, quiet=True, move_type="put"):
            return caller.msg(self.explain_full(container, item))
        self.send_room_message(
            self.put_message,
            mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True), "container": container},
            sound="You hear something move.",
        )


class CmdAttach(CmdPut):
    """Hang something from your belt (a waterskin, a pouch).

    Usage:
      attach <item> to <belt>
      attach <item>
    """

    key = "attach"
    aliases = ["hang"]
    put_message = "$You() $conj(attach) $obj(item) to $obj(container)."

    def func(self):
        self.args = re.sub(r"\s+(?:to|on|from)\s+", " in ", self.args.strip(), count=1)
        if " in " not in self.args:
            belt = next((obj for obj in carried_containers(self.caller) if getattr(obj, "attaches_only", False)), None)
            if not belt:
                return self.caller.msg("You have nothing to attach it to.")
            self.args = f"{self.args} in {belt.key}"
        super().func()


class CmdDetach(CarryCommand):
    """Take something off your belt, into your hand.

    Usage:
      detach <item>
    """

    key = "detach"
    aliases = ["unhook"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        name = self.args.strip()
        if not name:
            return caller.msg("Detach what?")
        item = caller.search_item(name, search_location=False)
        belt = item.location if item else None
        if not item or not getattr(belt, "attaches_only", False) or belt.location != caller:
            return caller.msg(f"You have no {name} on your belt.")
        if not caller.held_items.available_slots:
            return caller.msg("Your hands are full.")
        item.move_to(caller, quiet=True)
        self.send_room_message(
            "$You() $conj(detach) $obj(item) from $obj(belt).",
            mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True), "belt": belt},
        )


class CmdGive(CarryCommand):
    """Hand something you hold to someone.

    Usage:
      give <item> to <someone>
      give <item> = <someone>
    """

    key = "give"
    locks = "cmd:all()"
    arg_regex = r"\s|$"

    def func(self):
        caller = self.caller
        parts = re.split(r"\s+to\s+|\s*=\s*", self.args.strip(), maxsplit=1)
        if len(parts) < 2 or not parts[0] or not parts[1]:
            return caller.msg("Usage: give <item> to <someone>")
        item_name, target_name = parts

        item = self.find_carried(item_name)
        if not item:
            return caller.msg(f"You aren't carrying {item_name}.")

        target = caller.quiet_search(target_name, candidates=caller.location.contents)
        if not target:
            return caller.msg(f"You don't see {target_name}.")
        if target == caller:
            return caller.msg(f"You keep {self.get_display_name(item)} to yourself.")
        if not self.within_reach(target):
            return
        if not hasattr(target, "held_items"):
            return caller.msg(f"{self.get_display_name(target)} can't take anything.")
        if not item.at_pre_give(caller, target) or not self.ready_in_hand(item):
            return
        if not item.move_to(target, quiet=True, move_type="give"):
            return caller.msg(f"You could not give {self.get_display_name(item)} to {self.get_display_name(target)}.")

        self.send_room_message(
            "$You() $conj(give) $obj(item) to $you(target).",
            mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True), "target": target},
        )
        item.at_give(caller, target)


class CmdThrow(CarryCommand):
    """Throw something you hold, here or through an exit.

    Usage:
      throw <item>
      throw <item> <exit>

    Examples:
      throw stick
      throw stick east
    """

    key = "throw"
    locks = "cmd:all()"
    arg_regex = r"\s|$"

    def func(self):
        caller = self.caller
        args = self.args.strip()
        if not args:
            return caller.msg("Throw what?")

        exit_obj = None
        item_name = args
        words = args.rsplit(None, 1)
        if len(words) == 2:
            exit_obj = next(
                (obj for obj in caller.location.exits if words[1].lower() in [obj.key.lower(), *obj.aliases.all()]),
                None,
            )
            if exit_obj:
                item_name = words[0]

        item = self.find_carried(item_name) or caller.quiet_search(item_name, candidates=caller.location.contents)
        if not item:
            return caller.msg(f"You don't see {item_name}.")
        if caller.held_items.slots_needed(item) > 1:
            return caller.msg(f"{self.get_display_name(item)} is too heavy to throw.")
        if not self.ready_in_hand(item, allow_floor=True):
            return

        destination = exit_obj.destination if exit_obj else caller.location
        if not item.move_to(destination, quiet=True, move_type="throw"):
            return caller.msg(f"You can't throw {self.get_display_name(item)}.")

        if exit_obj:
            self.send_room_message(
                "$You() $conj(throw) $obj(item) $obj(way).",
                mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True), "way": exit_obj},
            )
            destination.msg_contents(
                "$obj(item) flies in and lands on the ground.",
                mapping={"item": DisplayNameWrapper(item, article=True, capitalize=True, command_narration=True)},
            )
        else:
            self.send_room_message(
                "$You() $conj(throw) $obj(item) across the ground.",
                mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True)},
            )

        for creature in caller.location.contents:
            if hasattr(creature, "at_thrown_nearby"):
                creature.at_thrown_nearby(item, caller, exit_obj)
