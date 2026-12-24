"""Picking things up, putting them in containers and dropping them.

Creatures have no loose inventory: everything they carry is held, worn, or
inside a carried container.
"""

import re

from commands.command import Command
from world.equipment.exceptions import CannotGrabError, HandsFullError, TooHeavyError
from world.geography import proximity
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


ALL = re.compile(r"^all\s+(?:(?:of\s+)?the\s+)?(.+)$", re.IGNORECASE)


def split_all(name: str) -> tuple[bool, str]:
    """'all firewood' -> (True, 'firewood'); anything else -> (False, name)."""
    match = ALL.match(name.strip())
    return (True, match.group(1).strip()) if match else (False, name.strip())


class CarryCommand(Command):
    def matches(self, name, candidates) -> list:
        if not candidates:
            return []
        return list(self.caller.search(name, candidates=candidates, quiet=True) or [])

    def reachable(self) -> dict[str, list]:
        """Everything the caller might mean, by where it is: in hand, worn, packed in
        a carried container, on the ground within reach, or further off."""
        caller = self.caller
        held = list(caller.held_items.all)
        ground = [obj for obj in caller.location.contents if obj != caller] if caller.location else []
        near = [obj for obj in ground if proximity.together(caller, obj)]
        return {
            "held": held,
            "worn": [obj for obj in caller.contents if obj not in held],
            "packed": [obj for container in carried_containers(caller) for obj in container.contents],
            "near": near,
            "far": [obj for obj in ground if obj not in near],
        }

    def find_items(self, name: str, order: tuple[str, ...], every: bool = False, exclude=()) -> list:
        """The first match for `name` looking in `order` (see `reachable`), or with
        `every` all of them in that order."""
        places = self.reachable()
        found = []
        for place in order:
            for obj in self.matches(name, places[place]):
                if obj not in found and obj not in exclude:
                    found.append(obj)
            if found and not every:
                return found[:1]
        return found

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

    def pick_up(self, item, container=None) -> bool:
        """Take `item` off the ground (or out of `container`, which need not be the
        caller's) into a free hand. Tells the caller why not and returns False."""
        caller = self.caller
        if item == caller:
            caller.msg("You can't get yourself.")
            return False
        if not self.within_reach(container or item):
            return False
        if not item.access(caller, "get") or not caller.held_items.is_holdable(item):
            caller.msg(item.db.get_err_msg or f"You can't pick up {self.get_display_name(item)}.")
            return False
        if not item.at_pre_get(caller):
            return False
        slots = self.grab_slots(item)
        if not slots or not self.take_in_hand(item, slots):
            return False
        item.at_get(caller)
        if container:
            self.send_room_message(
                "$You() $conj(take) $obj(item) out of $obj(container).",
                mapping={"item": with_weight(item), "container": container},
            )
        else:
            self.send_room_message("$You() $conj(pick) up $obj(item).", mapping={"item": with_weight(item)})
        return True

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
        if on_floor:
            return self.pick_up(item)

        slots = self.grab_slots(item)
        if not slots or not self.take_in_hand(item, slots):
            return False
        if source != caller:
            self.send_room_message(
                "$You() $conj(take) $obj(item) out of $obj(container).",
                mapping={"item": with_weight(item), "container": source},
            )
        return True

    def take_off(self, item) -> bool:
        """Take off something the caller wears, into a free hand."""
        caller = self.caller
        over = caller.equipment.covering(item)
        if over:
            caller.msg(f"{self.get_display_name(over)} is over {self.get_display_name(item)}. Take that off first.")
            return False
        try:
            slots = caller.held_items.choose_slots(item)
        except CannotGrabError:
            caller.msg(f"You need a free hand to take off {self.get_display_name(item)}.")
            return False
        caller.equipment.remove(item)
        caller.held_items.add(item, slots)
        self.send_room_message("$You() $conj(take) off $obj(item).", mapping={"item": item})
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
      get all <item>

    Without a container, takes it off the ground by you, or out of whatever
    you carry it in (backpack, pouch). With all, takes every one in reach, one
    at a time, until your hands are full. You need free hands: put things
    away or drop them first.
    """

    key = "get"
    aliases = ["grab", "take"]
    locks = "cmd:all()"
    arg_regex = r"\s|$"

    def func(self):
        caller = self.caller
        parts = re.split(r"\s+from\s+", self.args.strip(), maxsplit=1)
        every, item_name = split_all(parts[0])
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
            items = self.matches(item_name, container.contents)
            if not items:
                return caller.msg(f"There is no {item_name} in {self.get_display_name(container)}.")
        else:
            items = self.find_items(item_name, ("near", "packed", "far"), every=every)
            if not items:
                if self.find_items(item_name, ("held", "worn")):
                    return caller.msg(f"You already have {item_name}.")
                return caller.msg(f"You don't see {item_name}.")

        for item in items if every else items[:1]:
            if container or item.location == caller.location:
                done = self.pick_up(item, container)
            else:
                done = self.ready_in_hand(item)
            if not done:
                return


class CmdDrop(CarryCommand):
    """Drop something you are holding or carrying.

    Usage:
      drop <item>
      drop all <item>

    Something packed away is taken out first. With all, drops every one you
    carry, one at a time.
    """

    key = "drop"
    locks = "cmd:all()"
    arg_regex = r"\s|$"

    def func(self):
        caller = self.caller
        every, item_name = split_all(self.args)

        if not item_name:
            return caller.msg("Drop what?")

        items = self.find_items(item_name, ("held", "packed", "worn"), every=every)
        if every:
            items = [item for item in items if not is_worn(item)]
        if not items:
            return caller.msg(f"You aren't carrying {item_name}.")
        for item in items:
            if not self.drop(item):
                return

    def drop(self, item) -> bool:
        caller = self.caller
        if not self.ready_in_hand(item):
            return False
        if not item.at_pre_drop(caller):
            return False
        if not item.move_to(caller.location, quiet=True, move_type="drop"):
            caller.msg(f"You can't drop {self.get_display_name(item)}.")
            return False
        item.at_drop(caller)
        self.send_room_message(
            "$You() $conj(drop) $obj(item).",
            mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True)},
        )
        return True


def main_containers(caller) -> list:
    """Carried containers, the roomiest first (the backpack before a pouch)."""
    return sorted(carried_containers(caller), key=lambda container: -container.container_volume)


def stow(carrier, item):
    """Put `item` away in the roomiest carried container with room for it, saying so;
    return the container, or None if nothing has room."""
    for container in main_containers(carrier):
        if container != item and not contains(item, container) and container.can_hold_item(item):
            if item.move_to(container, quiet=True, move_type="put"):
                if carrier.location:
                    carrier.location.msg_contents(
                        "$You() $conj(put) $obj(item) in $obj(container).",
                        from_obj=carrier,
                        mapping={"item": item, "container": container},
                    )
                return container
    return None


class CmdPut(CarryCommand):
    """Put something into a container.

    Usage:
      put <item> in <container>
      put <item>
      put all <item> in <container>

    The item can be in your hand, on the ground by you (you pick it up
    first, so you need a free hand) or, when you name the container, packed
    in another container you carry. Without a container it goes into the
    roomiest container you carry (worn or held) that has room; things
    already packed stay where they are. With all, puts every item of that
    name in reach, one at a time, until one doesn't fit.
    """

    key = "put"
    locks = "cmd:all()"
    arg_regex = r"\s|$"
    put_message = "$You() $conj(put) $obj(item) in $obj(container)."
    takes_off = False

    def func(self):
        caller = self.caller
        parts = re.split(r"\s+(?:in|into)\s+|\s*=\s*", self.args.strip(), maxsplit=1)
        every, item_name = split_all(parts[0])
        container_name = parts[1] if len(parts) > 1 else ""

        if not item_name:
            return caller.msg(f"{self.key.capitalize()} what?")

        container = None
        if container_name:
            container = find_container(caller, container_name)
            if not container:
                return caller.msg(f"You don't see {container_name}.")
            if not is_container(container):
                return caller.msg(f"{self.get_display_name(container)} is not a container.")
            if not self.within_reach(container):
                return

        if container:
            order = ("held", "packed", "near", "worn", "far")
            exclude = [*container.contents, *([container] if every else [])]
        else:
            order = ("held", "near", "worn", "far")
            exclude = []
        items = self.find_items(item_name, order, every=every, exclude=exclude)
        if every:
            items = [item for item in items if not (is_worn(item) and not self.takes_off)]
        if not items:
            if container and self.matches(item_name, container.contents):
                return caller.msg(f"{item_name} is already in {self.get_display_name(container)}.")
            if not container and self.find_items(item_name, ("packed",)):
                return caller.msg(f"You have already put away {item_name}.")
            return caller.msg(f"You don't see {item_name}.")
        for item in items:
            if not self.put(item, container):
                return

    def put(self, item, container=None) -> bool:
        caller = self.caller
        if container is not None:
            if contains(item, container):
                caller.msg(f"You can't put {self.get_display_name(item)} inside itself.")
                return False
            if item.location == container:
                caller.msg(f"{self.get_display_name(item)} is already in {self.get_display_name(container)}.")
                return False
            if not container.can_hold_item(item):
                caller.msg(self.explain_full(container, item))
                return False
        else:
            container = next(
                (
                    candidate
                    for candidate in main_containers(caller)
                    if not contains(item, candidate) and item.location != candidate and candidate.can_hold_item(item)
                ),
                None,
            )
            if not container:
                caller.msg(f"You have nowhere to put {self.get_display_name(item)}.")
                return False

        if is_worn(item) and item.location == caller:
            if not self.takes_off:
                caller.msg(f"You are wearing {self.get_display_name(item)}. Take it off first.")
                return False
            if not self.take_off(item):
                return False
        elif not self.ready_in_hand(item, allow_floor=True):
            return False

        if not item.move_to(container, quiet=True, move_type="put"):
            caller.msg(self.explain_full(container, item))
            return False
        self.send_room_message(
            self.put_message,
            mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True), "container": container},
            sound="You hear something move.",
        )
        return True


class CmdStore(CmdPut):
    """Put something away in your pack in one go.

    Usage:
      store <item>
      store all <item>
      store <item> in <container>

    Picks it up if it lies by you, takes it out of your hand, or takes it off
    if you wear it, then puts it in the roomiest container you carry with
    room for it (your backpack), or in the one you name.
    """

    key = "store"
    aliases = ["stow"]
    takes_off = True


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
      throw <item> at <animal>

    Thrown at a wild animal, a spear can bring down a deer, a stone a hare; from close
    by you hit twice as often as from afar. The hunting skill helps.

    Examples:
      throw stick
      throw spear at deer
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

        if " at " in args:
            item_name, _at, target_name = args.partition(" at ")
            return self.throw_at(item_name.strip(), target_name.strip())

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

        if exit_obj and exit_obj.travel_seconds(caller):
            return caller.msg("You can't throw anything that far.")

        item = self.find_carried(item_name) or caller.quiet_search(item_name, candidates=caller.location.contents)
        if not item:
            return caller.msg(f"You don't see {item_name}.")
        if caller.held_items.slots_needed(item) > 1:
            return caller.msg(f"{self.get_display_name(item)} is too heavy to throw.")
        if not self.ready_in_hand(item, allow_floor=True):
            return

        self.launch(item, exit_obj)

    def throw_at(self, item_name, target_name):
        from world.creatures.hunting import hurl_at

        caller = self.caller
        target = caller.search(target_name)
        if not target:
            return
        if not getattr(target, "wild", False) or getattr(target, "is_dead", False):
            return caller.msg("You wouldn't throw things at that.")
        item = self.find_carried(item_name)
        if not item:
            return caller.msg(f"You don't have {item_name}.")
        if caller.held_items.slots_needed(item) > 1:
            return caller.msg(f"{self.get_display_name(item)} is too heavy to throw.")
        if not self.ready_in_hand(item):
            return
        item.move_to(caller.location, quiet=True, move_type="throw")
        self.send_room_message(
            "$You() $conj(throw) $obj(item) at $obj(target).",
            mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True), "target": target},
        )
        if not hurl_at(caller, item, target):
            caller.msg("You miss.")

    def launch(self, item, exit_obj):
        """Let go of `item`, across the ground or through an exit."""
        caller = self.caller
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
