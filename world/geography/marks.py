"""Marks: names a person gives to spots out in the open, to find their way back.

`mark spring as base` names the spring; with nothing by you, `mark here as base`
leaves a Marker at your feet that only you can see. Marks are kept on the person
(attribute "marks", category "geography") as name -> {"area": id, "target": id}.
`travel base` then follows the quickest way you know to the mark's area and walks
up to what you marked.
"""

from __future__ import annotations

from evennia import AttributeProperty, create_object, search_object

from typeclasses.objects import Object

from . import proximity
from .memory import remember_water

MARKS = "marks"
MEMORY = "geography"


class Marker(Object):
    """A spot someone marked where nothing else stood: seen only by them."""

    owner_id = AttributeProperty(default=None, category=MEMORY)
    default_weight = 0
    default_volume = 0

    def claim(self, owner) -> None:
        self.owner_id = owner.id
        self.locks.add(f"view:id({owner.id});search:id({owner.id});get:false();puppet:false()")

    def get_display_states(self, looker, **kwargs) -> list[str]:
        return ["your mark", *super().get_display_states(looker, **kwargs)]


def marks(person) -> dict[str, dict]:
    return dict(person.attributes.get(MARKS, default={}, category=MEMORY))


def _save(person, found: dict) -> None:
    if found:
        person.attributes.add(MARKS, found, category=MEMORY)
    else:
        person.attributes.remove(MARKS, category=MEMORY)


def _get(obj_id):
    found = search_object(f"#{obj_id}") if obj_id else []
    return found[0] if found else None


def area_of(mark: dict):
    return _get(mark.get("area"))


def target_of(mark: dict):
    return _get(mark.get("target"))


def find(person, name: str) -> tuple[str, dict] | None:
    """The mark called `name` (or starting with it), as (name, mark)."""
    name = name.strip().lower()
    found = marks(person)
    if name in found:
        return name, found[name]
    starts = [key for key in found if key.startswith(name)]
    return (starts[0], found[starts[0]]) if len(starts) == 1 else None


def forget(person, name: str) -> bool:
    found = marks(person)
    mark = found.pop(name, None)
    if mark is None:
        return False
    target = target_of(mark)
    if isinstance(target, Marker) and target.owner_id == person.id:
        target.delete()
    _save(person, found)
    return True


def thing_by(person):
    """Something lying or standing by the person (not a creature, not carried)."""
    location = person.location
    spot = proximity.spot_of(person)
    if location is None or spot is None:
        return None
    for obj in proximity.members(location, spot):
        if obj == person or obj.destination or obj.tags.has("living_being", category="living_state"):
            continue
        if hasattr(obj, "has_account") and obj.has_account:
            continue
        return obj
    return None


def put_mark(person, name: str, target=None):
    """Mark `target` (or what is by the person, or a new Marker at their feet) as `name`;
    return what was marked."""
    forget(person, name)
    if target is None:
        target = thing_by(person)
    if target is None:
        target = create_object(Marker, key=name, location=person.location)
        target.claim(person)
        if proximity.uses_spots(person.location):
            proximity.join([target], person)
    if target.is_typeclass("world.physical.liquid.WaterSource", exact=False):
        remember_water(person, target)
    found = marks(person)
    found[name] = {"area": person.location.id, "target": target.id}
    _save(person, found)
    return target
