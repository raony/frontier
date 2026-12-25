"""Picking things up, putting them in containers and dropping them.

Creatures have no loose inventory: everything they carry is held, worn, or
inside a carried container.
"""

import math
import re

from commands.command import Command
from world.equipment.exceptions import CannotGrabError, HandsFullError, TooHeavyError
from world.equipment.stacking import called, counted_mix, is_stack, unpacked
from world.geography import proximity
from world.physical.container import is_container
from world.utils import DisplayNameWrapper, matching, with_article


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


AMOUNT = re.compile(r"^(\d+)\s+(.+)$")
WORDS = ("two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def split_amount(name: str) -> tuple[float | None, str]:
    """'all poles' -> (inf, 'poles'), '3 poles' and 'three poles' -> (3, 'poles'); a bare
    name -> (None, name)."""
    every, name = split_all(name)
    if every:
        return math.inf, name
    match = AMOUNT.match(name)
    if match and int(match.group(1)) > 0:
        return int(match.group(1)), match.group(2).strip()
    first, _space, rest = name.partition(" ")
    if first.lower() in WORDS and rest:
        return WORDS.index(first.lower()) + 2, rest.strip()
    return None, name


class Named:
    """Words standing in for an object in a message."""

    is_display_wrapper = True

    def __init__(self, text: str):
        self.text = text

    def get_display_name(self, looker=None, **kwargs) -> str:
        return self.text


class CarryCommand(Command):
    def matches(self, name, candidates) -> list:
        return matching(self.caller, name, candidates)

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

    def take_in_hand(self, item) -> bool:
        """Get `item` into a free hand, or onto more of the same in one. Tells the caller
        why not and returns False."""
        held = self.caller.held_items
        stacks = held.partner_for(item) is not None
        slots = [] if stacks else self.grab_slots(item)
        if not (stacks or slots) or not item.move_to(self.caller, quiet=True, move_type="hold"):
            return False
        return held.stack_up(item) if stacks else held.add(item, slots)

    def in_hand(self, item) -> bool:
        held = self.caller.held_items.all
        return item in held or (is_stack(item.location) and item.location in held)

    def tell_of(self, text: str, pieces: list, **mapping) -> None:
        """Narrate what is done with several of a kind at once; `$obj(items)` names them."""
        self.send_room_message(text, mapping={"items": Named(counted_mix(pieces)), **mapping})

    def held_pieces(self, name: str, limit: float) -> list:
        """Up to `limit` single things of that name out of the caller's hands."""
        caller = self.caller
        found = self.matches(name, caller.held_items.all)
        pieces = [piece for obj in found for piece in (called(caller, name, obj) if is_stack(obj) else [obj])]
        return pieces[: int(min(limit, len(pieces)))]

    def find_carried(self, name):
        """Something the caller holds, wears or has packed in a carried container."""
        return self.caller.search_item(name, search_location=False)

    def pick_up(self, item, container=None, quiet=False) -> bool:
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
        if not self.take_in_hand(item):
            return False
        item.at_get(caller)
        if quiet:
            return True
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
        if self.in_hand(item):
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

        if not self.take_in_hand(item):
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
      get 4 <item>

    Without a container, takes it off the ground by you, or out of whatever
    you carry it in (backpack, pouch). With all or a number, takes that many, or
    as many as you can hold. Things of a kind (firewood, poles, stones, food) go
    in one stack in your hands, as many as you can lift and get your arms around.
    To carry more, `tie` them into a bundle for your back.
    """

    key = "get"
    aliases = ["grab", "take"]
    locks = "cmd:all()"
    arg_regex = r"\s|$"

    def func(self):
        caller = self.caller
        parts = re.split(r"\s+from\s+", self.args.strip(), maxsplit=1)
        limit, item_name = split_amount(parts[0])
        every = limit is not None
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

        if every:
            loose = [item for item in items if getattr(item, "stackable", False)]
            if loose and (container or loose[0].location == caller.location):
                source = loose[0].location
                return self.take_several([item for item in loose if item.location == source], limit, container)
            items = items[: int(min(limit, len(items)))]
        for item in items if every else items[:1]:
            if container or item.location == caller.location:
                done = self.pick_up(item, container)
            else:
                done = self.ready_in_hand(item)
            if not done:
                return


    def take_several(self, items, limit, container) -> None:
        """Take as many as the hands will hold, and say so once."""
        wanted = items[: int(min(limit, len(items)))]
        held = self.caller.held_items
        taken = []
        for item in wanted:
            if taken and not held.has_room_for(item):
                break
            if not self.pick_up(item, container, quiet=True):
                break
            taken.append(item)
        if not taken:
            return
        if container:
            self.tell_of("$You() $conj(take) $obj(items) out of $obj(container).", taken, container=container)
        else:
            self.tell_of("$You() $conj(pick) up $obj(items).", taken)
        if len(taken) < len(wanted):
            self.caller.msg("You can't hold any more.")


class CmdDrop(CarryCommand):
    """Drop something you are holding or carrying.

    Usage:
      drop <item>
      drop all <item>
      drop 2 <item>

    Something packed away is taken out first. A stack in your hands is dropped
    whole, unless you say how many. With all, drops every one you carry.
    """

    key = "drop"
    locks = "cmd:all()"
    arg_regex = r"\s|$"

    def func(self):
        caller = self.caller
        limit, item_name = split_amount(self.args)
        every = limit is not None

        if not item_name:
            return caller.msg("Drop what?")
        if every and limit < math.inf:
            pieces = self.held_pieces(item_name, limit)
            if pieces:
                return self.drop_several(pieces)

        items = self.find_items(item_name, ("held", "packed", "worn"), every=every)
        if every:
            items = [item for item in items if not is_worn(item)]
            items = items[: int(min(limit, len(items)))]
        if not items:
            return caller.msg(f"You aren't carrying {item_name}.")
        for item in items:
            if not self.drop(item):
                return

    def drop_several(self, pieces) -> None:
        caller = self.caller
        for piece in pieces:
            piece.move_to(caller.location, quiet=True, move_type="drop")
        self.lay_by_caller(pieces)
        self.tell_of("$You() $conj(drop) $obj(items).", pieces)

    def lay_by_caller(self, pieces) -> None:
        if proximity.uses_spots(self.caller.location):
            proximity.join(pieces, self.caller)

    def drop(self, item) -> bool:
        caller = self.caller
        if is_worn(item) and getattr(item, "comes_off_on_the_ground", False):
            caller.equipment.remove(item)
        elif not self.ready_in_hand(item):
            return False
        if not item.at_pre_drop(caller):
            return False
        name = Named(with_article(self.get_display_name(item), item))
        if not item.move_to(caller.location, quiet=True, move_type="drop"):
            caller.msg(f"You can't drop {self.get_display_name(item)}.")
            return False
        item.at_drop(caller)
        self.send_room_message("$You() $conj(drop) $obj(item).", mapping={"item": name})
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
      put 3 <item> in <container>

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
        limit, item_name = split_amount(parts[0])
        every = limit is not None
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
        if every and limit < math.inf:
            items = unpacked(items)[: int(limit)]
        if not items:
            if container and self.matches(item_name, container.contents):
                return caller.msg(f"{item_name} is already in {self.get_display_name(container)}.")
            if not container and self.find_items(item_name, ("packed",)):
                return caller.msg(f"You have already put away {item_name}.")
            return caller.msg(f"You don't see {item_name}.")
        for item in items:
            if not self.put(item, container):
                return

    def put_stack(self, stack, container) -> bool:
        """Put away as much of a stack as fits, saying so once."""
        caller, put = self.caller, []
        places = [container] if container is not None else main_containers(caller)
        for piece in reversed(stack.pieces):
            place = next((place for place in places if place.can_hold_item(piece)), None)
            if place is None or (put and place != put[0].location):
                break
            piece.move_to(place, quiet=True, move_type="put")
            put.append(piece)
        if put:
            self.tell_of(self.put_message.replace("$obj(item)", "$obj(items)"), put, container=put[0].location)
        elif container is not None:
            caller.msg(self.explain_full(container, stack.pieces[0]))
        else:
            caller.msg(f"You have nowhere to put {self.get_display_name(stack)}.")
        return bool(put)

    def put(self, item, container=None) -> bool:
        caller = self.caller
        if is_stack(item):
            return self.put_stack(item, container)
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
        if not caller.held_items.has_room_for(item):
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
      give 2 <item> to <someone>

    A stack is handed over whole, or as much of it as they can hold, unless you say how many.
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
        limit, item_name = split_amount(item_name)
        found = self.find_items(item_name, ("held",))
        item = found[0] if found else self.find_carried(item_name)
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
        if is_stack(item):
            pieces = item.pieces if limit is None else self.held_pieces(item_name, limit)
            return self.give_several(pieces, target)
        if not item.at_pre_give(caller, target) or not self.ready_in_hand(item):
            return
        if not item.move_to(target, quiet=True, move_type="give"):
            return caller.msg(f"You could not give {self.get_display_name(item)} to {self.get_display_name(target)}.")

        self.send_room_message(
            "$You() $conj(give) $obj(item) to $you(target).",
            mapping={"item": DisplayNameWrapper(item, article=True, command_narration=True), "target": target},
        )
        item.at_give(caller, target)

    def give_several(self, pieces, target) -> None:
        given = []
        for piece in pieces:
            if not target.held_items.has_room_for(piece):
                break
            piece.move_to(target, quiet=True, move_type="give")
            given.append(piece)
        if not given:
            return self.caller.msg(f"{self.get_display_name(target)} has no free grip for that.")
        self.tell_of("$You() $conj(give) $obj(items) to $you(target).", given, target=target)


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


class CmdTie(CarryCommand):
    """Tie things together into a bundle to carry on your back.

    Usage:
      tie <items>
      tie 6 <items>
      tie log

    Takes a cord, or a bundle of fibres, and what you hold or have lying by you: firewood,
    poles, planks, a log. Then `wear bundle`: on your back a load weighs on you half as
    much as in your hands, and leaves them free. It goes over a backpack, or on a horse
    (`wear bundle on horse`). `untie bundle` gives it all back, the cord too.
    """

    key = "tie"
    aliases = ["bundle", "tie up"]
    locks = "cmd:all()"

    def func(self):
        from commands.spans import start_for
        from world.equipment.tying import Tie

        limit, name = split_amount(self.args.strip().removeprefix("up "))
        if not name:
            return self.caller.msg("Tie up what?")
        limit = 0 if limit in (None, math.inf) else limit
        start_for(self, Tie, "$You() $conj(start) tying a bundle.", None, wanted=name, limit=limit)


class CmdUntie(CarryCommand):
    """Undo a bundle. What was in it comes to lie by you.

    Usage:
      untie <bundle>
    """

    key = "untie"
    locks = "cmd:all()"

    def func(self):
        from typeclasses.stacks import Bundle

        caller = self.caller
        near = [obj for obj in caller.location.contents if proximity.together(caller, obj)]
        bundles = [obj for obj in (*caller.contents, *near) if isinstance(obj, Bundle)]
        found = self.matches(self.args.strip(), bundles) if self.args.strip() else bundles
        if not found:
            return caller.msg("You see no such bundle by you.")
        name = Named(self.get_display_name(found[0]))
        if is_worn(found[0]):
            caller.equipment.remove(found[0])
        found[0].open_up(caller)
        self.send_room_message("$You() $conj(untie) $obj(bundle).", mapping={"bundle": name})
