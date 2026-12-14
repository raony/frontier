"""Body part and body plan definitions."""

from __future__ import annotations

from dataclasses import dataclass, field

GRASP = "grasp"
WALK = "walk"
SEE = "see"
HEAR = "hear"
EAT = "eat"


@dataclass(frozen=True)
class BodyPart:
    """A part of a body plan.

    `attached_to` names the part this one hangs from: losing an arm also loses
    the hand attached to it. `wear_slots` are the slots wearable items can
    cover on this part. A creature dies when it loses a `vital` part.
    """

    key: str
    attached_to: str | None = None
    capabilities: frozenset[str] = frozenset()
    wear_slots: tuple[str, ...] = ()
    vital: bool = False

    @property
    def name(self) -> str:
        return self.key


@dataclass(frozen=True)
class BodyPlan:
    key: str
    parts: tuple[BodyPart, ...]
    wear_locations: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def part(self, key: str) -> BodyPart | None:
        return next((part for part in self.parts if part.key == key), None)

    def attached_to(self, key: str) -> list[BodyPart]:
        """Every part that hangs from `key`, directly or indirectly."""
        attached = []
        for part in self.parts:
            if part.attached_to == key:
                attached.append(part)
                attached.extend(self.attached_to(part.key))
        return attached
