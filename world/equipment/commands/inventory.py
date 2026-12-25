"""Inventory: what is in your hands, what you wear, and what is inside them."""

from commands.command import Command
from world.physical.container import is_container
from world.utils import with_article


class CmdInventory(Command):
    """List what you hold, what you wear and what your containers hold.

    Usage:
      inventory
      inv
      i
    """

    key = "inventory"
    aliases = ["inv", "i"]
    locks = "cmd:all()"
    arg_regex = r"$"

    def func(self):
        caller = self.caller
        held_items = caller.held_items
        held = held_items.all
        worn = caller.equipment.all
        loose = [obj for obj in caller.contents if obj not in held and obj not in worn]

        lines = []
        listed = set()
        for slot in held_items.slots:
            if slot in listed:
                continue
            in_slot = held_items.items_held_with([slot])
            if not in_slot:
                lines.append(f"{slot.capitalize()}: nothing")
                continue
            item = in_slot[0]
            listed.update(held_items.get_slots_for(item))
            lines.append(f"{held_items.describe(item).capitalize()}: {self.name(item)}")
            lines.extend(self.contents_of(item, depth=1))

        for title, items in (("Wearing", worn), ("Carrying", loose)):
            if items:
                lines.append(f"{title}:")
                for item in items:
                    suffix = f" ({item.wear_location})" if title == "Wearing" else ""
                    lines.append(f"  {self.name(item)}{suffix}")
                    lines.extend(self.contents_of(item, depth=2))

        if not lines:
            lines.append("You are not carrying anything.")
        caller.msg(text=("\n".join(lines), {"type": "inventory"}))

    def name(self, item) -> str:
        return with_article(item.get_display_name(self.caller, hide_position=True), item)

    def contents_of(self, container, depth) -> list[str]:
        if not is_container(container):
            return []
        lines = []
        alike: dict[str, list] = {}
        for item in container.contents:
            alike.setdefault(self.name(item), []).append(item)
        for name, items in alike.items():
            if len(items) > 1:
                name = items[0].get_numbered_name(len(items), self.caller, hide_position=True)[1]
            lines.append(f"{'  ' * depth}{name}")
            for item in items:
                lines.extend(self.contents_of(item, depth + 1))
        return lines
