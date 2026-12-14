"""The body handler: which parts a creature has and what they let it do."""

from __future__ import annotations

from evennia.utils.utils import lazy_property

from world.utils import null_func

from .parts import GRASP, WALK, BodyPart, BodyPlan
from .plans import get_plan

CATEGORY = "body"
CRAWL_FACTOR = 4.0
GAIT_VERBS = {"limp": "limp", "crawl": "crawl"}


class BodyHandler:
    def __init__(self, obj):
        self.obj = obj

    @property
    def plan(self) -> BodyPlan:
        return get_plan(self.obj.attributes.get("plan", category=CATEGORY, default=self.obj.body_plan))

    @property
    def missing(self) -> list[str]:
        return list(self.obj.attributes.get("missing", category=CATEGORY, default=[]))

    def _set_missing(self, keys: list[str]) -> None:
        self.obj.attributes.add("missing", sorted(set(keys)), category=CATEGORY)

    @property
    def parts(self) -> list[BodyPart]:
        missing = set(self.missing)
        return [part for part in self.plan.parts if part.key not in missing]

    def get(self, key: str) -> BodyPart | None:
        return next((part for part in self.parts if part.key == key), None)

    def has(self, key: str) -> bool:
        return self.get(key) is not None

    def parts_with(self, capability: str) -> list[BodyPart]:
        return [part for part in self.parts if capability in part.capabilities]

    def can(self, capability: str, count: int = 1) -> bool:
        return len(self.parts_with(capability)) >= count

    @property
    def wear_slots(self) -> list[str]:
        return [slot for part in self.parts for slot in part.wear_slots]

    def wear_location_slots(self, location: str) -> tuple[str, ...] | None:
        """Slots a wearable for `location` (e.g. 'feet') covers on this body plan."""
        return self.plan.wear_locations.get(location)

    def part_with_slot(self, slot: str) -> BodyPart | None:
        return next((part for part in self.plan.parts if slot in part.wear_slots), None)

    @property
    def gait(self) -> str:
        """walk, limp, crawl or immobile, from the walking parts left."""
        total = len([part for part in self.plan.parts if WALK in part.capabilities])
        present = len(self.parts_with(WALK))
        if total and present == total:
            return "walk"
        if total and present / total >= 0.5:
            return "limp"
        if self.can(GRASP):
            return "crawl"
        return "immobile"

    @property
    def movement_factor(self) -> float:
        """Multiplier on the effort of moving with the current gait."""
        gait = self.gait
        if gait == "walk":
            return 1.0
        if gait == "limp":
            total = len([part for part in self.plan.parts if WALK in part.capabilities])
            return total / len(self.parts_with(WALK))
        if gait == "crawl":
            return CRAWL_FACTOR
        return float("inf")

    @property
    def missing_roots(self) -> list[BodyPart]:
        """Missing parts whose parent is still present (a lost arm, not its hand too)."""
        missing = set(self.missing)
        return [
            part
            for part in self.plan.parts
            if part.key in missing and (part.attached_to is None or part.attached_to not in missing)
        ]

    def lose(self, key: str) -> list[BodyPart]:
        """Remove a part and everything attached to it. Returns the parts lost."""
        part = self.get(key)
        if not part:
            return []
        lost = [part] + [attached for attached in self.plan.attached_to(key) if self.has(attached.key)]
        self._set_missing(self.missing + [lost_part.key for lost_part in lost])
        self.obj.at_body_parts_lost(lost)
        return lost

    def restore(self, key: str | None = None) -> None:
        """Restore one part (and the parts it hangs from), or the whole body."""
        if key is None:
            self._set_missing([])
            return
        if not self.plan.part(key):
            raise ValueError(f"No such body part: {key}.")
        restored = {key}
        part = self.plan.part(key)
        while part.attached_to:
            restored.add(part.attached_to)
            part = self.plan.part(part.attached_to)
        self._set_missing([missing for missing in self.missing if missing not in restored])


class BodyMixin:
    """Gives an object a body. Set `body_plan` on the typeclass."""

    body_plan = "humanoid"

    @lazy_property
    def body(self) -> BodyHandler:
        return BodyHandler(self)

    def get_display_desc(self, looker, **kwargs):
        desc = super().get_display_desc(looker, **kwargs)
        missing = [part.name for part in self.body.missing_roots]
        if not missing:
            return desc
        parts = " and ".join(missing)
        if looker == self:
            return f"{desc}\nYou are missing your {parts}."
        name = self.get_display_name(looker, command_narration=True)
        return f"{desc}\n{name[:1].upper()}{name[1:]} is missing a {parts}."

    def movement_cost(self, base: float) -> float:
        cost = base * self.body.movement_factor
        return getattr(super(), "movement_cost", lambda value: value)(cost)

    def at_pre_move(self, destination, move_type="move", **kwargs):
        if move_type == "traverse" and self.body.gait == "immobile":
            self.msg("You can't move.")
            return False
        return super().at_pre_move(destination, move_type=move_type, **kwargs)

    def announce_move_from(self, destination, msg=None, mapping=None, move_type="move", **kwargs):
        gait = self.body.gait
        if msg is None and move_type == "traverse" and gait in GAIT_VERBS:
            msg = f"$You() $conj({GAIT_VERBS[gait]}) away, heading for {{destination}}."
        super().announce_move_from(destination, msg=msg, mapping=mapping, move_type=move_type, **kwargs)

    def announce_move_to(self, source_location, msg=None, mapping=None, move_type="move", **kwargs):
        gait = self.body.gait
        if msg is None and move_type == "traverse" and gait in GAIT_VERBS:
            msg = f"$You() $conj({GAIT_VERBS[gait]}) in from {{origin}}."
        super().announce_move_to(source_location, msg=msg, mapping=mapping, move_type=move_type, **kwargs)

    def at_body_parts_lost(self, parts: list[BodyPart]) -> None:
        getattr(super(), "at_body_parts_lost", null_func)(parts)
        if any(part.vital for part in parts) and hasattr(self, "die") and not getattr(self, "is_dead", False):
            self.die()
