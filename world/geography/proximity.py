"""Being close to something inside an area a mile across.

An area holds everyone in it, so all of them see and hear what goes on there,
but only things that have come together can touch. Coming together is a *spot*:
a label (attribute "spot") shared by the objects that met. A spot exists only
while at least two things share it; whoever is left alone goes back to no spot.

- `approach` (an action) puts you, and whoever goes with you, in the spot of
  what you approached, making one if it had none.
- Leaving the area, stepping away, or picking the last thing up dissolves it.
- Dropping something puts it in a spot with you.
- Throwing something across the area leaves it with no spot, but the thrower
  keeps it in sight (attribute "watching") until they move, change spot or
  start something that takes time (other than approaching it).

Small things (not `conspicuous`) can only be seen from their own spot, so an
item left lying with no spot is lost to sight, except to a person who left it there:
they remember where it lies (attribute "left") until they leave the area or someone
takes it. Large things (fires, bushes) and
people are seen across the area. Elusive creatures (animals, `elusiveness`)
have to be noticed first: each onlooker that `tracks_sight` keeps the ids it
has made out (attribute "sighted"), starting afresh in every area it enters. Rooms that don't `use_spots` (old
hand-built rooms, caves, indoors) keep everything within reach.
"""

from __future__ import annotations

import random
import uuid

CATEGORY = "proximity"
KEY = "spot"
WATCHING = "watching"
SIGHTED = "sighted"
LEFT = "left"
NOTICE = 1.0
MAX_NOTICE = 0.98
OPEN_SIGHT = 0.9
CLOSED_SIGHT = 0.5
OPEN_COVER = 0.5
CLOSED_COVER = 1.0


def uses_spots(location) -> bool:
    return bool(getattr(location, "uses_spots", False))


def spot_of(obj) -> str | None:
    return obj.attributes.get(KEY, category=CATEGORY)


def _set_spot(obj, spot: str | None) -> None:
    if spot is None:
        obj.attributes.remove(KEY, category=CATEGORY)
    else:
        obj.attributes.add(KEY, spot, category=CATEGORY)


def members(location, spot: str | None) -> list:
    if spot is None or location is None:
        return []
    return [obj for obj in location.contents if spot_of(obj) == spot]


def on_the_ground(obj):
    """What `obj` is part of out in the room: itself, or whoever carries it (nested)."""
    while obj.location is not None and obj.location.location is not None:
        obj = obj.location
    return obj


def companions(creature) -> list:
    """Who goes along with `creature`: what it rides or leads, who leads or rides it,
    pets following it."""
    location = creature.location
    if location is None:
        return []
    found = []
    for name in ("mount", "rider", "leader"):
        other = getattr(creature, name, None)
        if other is not None and other.location == location:
            found.append(other)
    followers = getattr(creature, "followers_in", None)
    if followers is not None:
        found.extend(followers(location))
    return [obj for index, obj in enumerate(found) if obj != creature and obj not in found[:index]]


def party(creature) -> list:
    """`creature` and everyone who goes along with it, followed through each other."""
    group = [creature]
    pending = [creature]
    while pending:
        for other in companions(pending.pop()):
            if other not in group:
                group.append(other)
                pending.append(other)
    return group


def together(a, b) -> bool:
    """Close enough to touch."""
    a, b = on_the_ground(a), on_the_ground(b)
    if a == b:
        return True
    location = a.location
    if location is None or location != b.location:
        return False
    if not uses_spots(location):
        return True
    spot = spot_of(a)
    return spot is not None and spot == spot_of(b)


def watching(viewer) -> list:
    return viewer.attributes.get(WATCHING, default=[], category=CATEGORY) if hasattr(viewer, "attributes") else []


def watch(viewer, obj) -> None:
    """`viewer` keeps an eye on `obj` (something it just threw)."""
    viewer.attributes.add(WATCHING, [*watching(viewer), obj.id], category=CATEGORY)


def stop_watching(viewer, keep=()) -> None:
    """`viewer` stops keeping an eye on what it was watching, except the ids in `keep`."""
    kept = [obj_id for obj_id in watching(viewer) if obj_id in keep]
    if kept:
        viewer.attributes.add(WATCHING, kept, category=CATEGORY)
    else:
        viewer.attributes.remove(WATCHING, category=CATEGORY)


def left_behind(viewer) -> list:
    """Ids of the small things in its area `viewer` walked away from and could find again."""
    return viewer.attributes.get(LEFT, default=[], category=CATEGORY) if hasattr(viewer, "attributes") else []


def remember_left(viewer, things: list) -> None:
    ids = [obj.id for obj in things if not getattr(obj, "conspicuous", True)]
    known = left_behind(viewer)
    new = [obj_id for obj_id in ids if obj_id not in known]
    if new:
        viewer.attributes.add(LEFT, [*known, *new], category=CATEGORY)


def sighted(viewer) -> list:
    """Ids of the elusive creatures `viewer` has made out in its area."""
    return viewer.attributes.get(SIGHTED, default=[], category=CATEGORY) if hasattr(viewer, "attributes") else []


def tracks_sight(viewer) -> bool:
    """Whether `viewer` keeps track of what it has noticed (people do; animals just react)."""
    return bool(getattr(viewer, "tracks_sight", False))


def elusive(obj) -> bool:
    """A living creature that has to be noticed before it is seen."""
    return getattr(obj, "elusiveness", 0) > 0 and not getattr(obj, "is_dead", True)


def catch_sight_of(viewer, creature) -> None:
    if tracks_sight(viewer) and elusive(creature) and creature.id not in sighted(viewer):
        viewer.attributes.add(SIGHTED, [*sighted(viewer), creature.id], category=CATEGORY)


def lose_sight_of(viewer, creature) -> None:
    seen = sighted(viewer)
    if creature.id in seen:
        viewer.attributes.add(SIGHTED, [obj_id for obj_id in seen if obj_id != creature.id], category=CATEGORY)


def sight(location) -> float:
    """How well things far off in `location` are seen: open land better than forest."""
    biome = getattr(location, "biome", None)
    return CLOSED_SIGHT if biome is not None and not biome.open_sight else OPEN_SIGHT


def cover(location) -> float:
    """How easily something slips out of sight in `location`."""
    biome = getattr(location, "biome", None)
    return CLOSED_COVER if biome is not None and not biome.open_sight else OPEN_COVER


def visibility(target) -> float:
    """How much `target` stands out where it is: less if small and wary in cover, less
    if it keeps hidden (`concealment`, lowered by stealth)."""
    shown = 1 - getattr(target, "elusiveness", 0) * cover(target.location)
    return max(0.0, shown) * getattr(target, "concealment", 1.0)


def notice_chance(viewer, target, close: bool = False) -> float:
    """The chance that `viewer` makes out `target` at one look: its perception, how far
    off it is (right by it, or coming up to it, is easiest) and how much it stands out."""
    near = close or together(viewer, target)
    distance = 1.0 if near else sight(target.location)
    perception = getattr(viewer, "perception", 1.0)
    return min(MAX_NOTICE, NOTICE * perception * distance * visibility(target))


def notices(viewer, target, close: bool = False) -> bool:
    return random.random() < notice_chance(viewer, target, close=close)


def can_look(viewer) -> bool:
    """Whether `viewer` can see at all where it is (eyes, light)."""
    vision = getattr(viewer, "vision", None)
    return vision is None or vision.can_see


def watchers(obj) -> list:
    """Who in `obj`'s area keeps track of what they have noticed."""
    location = obj.location
    if location is None:
        return []
    return [other for other in location.contents if other != obj and tracks_sight(other)]


def observers(creature) -> list:
    """Living things in the same area that might be watching `creature`."""
    location = creature.location
    if location is None:
        return []
    return [obj for obj in location.contents if obj != creature and obj.tags.has("living_being", category="living_state")]


def can_see(viewer, obj) -> bool:
    """Whether `viewer`, standing in the same area, can make `obj` out at all (light aside)."""
    ground = on_the_ground(obj)
    location = ground.location
    if location is None or not uses_spots(location):
        return True
    if getattr(viewer, "location", None) is None or on_the_ground(viewer).location != location:
        return True
    if together(viewer, ground):
        return True
    if elusive(ground) and tracks_sight(viewer):
        return ground.id in sighted(viewer)
    return getattr(ground, "conspicuous", True) or ground.id in (*watching(viewer), *left_behind(viewer))


def look_about(viewer, quiet: bool = False) -> list:
    """`viewer` looks over its area and may notice elusive creatures it hadn't made out.
    Returns what it noticed; unless `quiet`, tells it."""
    location = viewer.location
    if location is None or not uses_spots(location) or not tracks_sight(viewer) or not can_look(viewer):
        return []
    found = []
    for obj in location.contents:
        if obj != viewer and elusive(obj) and not can_see(viewer, obj) and notices(viewer, obj):
            catch_sight_of(viewer, obj)
            found.append(obj)
    if found and not quiet:
        for obj in found:
            viewer.msg(f"You notice {obj.get_display_name(viewer, command_narration=True)} in the distance.")
    return found


def get_noticed(creature, quiet: bool = False) -> list:
    """Whoever in the area hasn't made `creature` out may notice it now."""
    if not elusive(creature) or not uses_spots(creature.location):
        return []
    found = []
    for viewer in watchers(creature):
        if can_look(viewer) and not can_see(viewer, creature) and notices(viewer, creature):
            catch_sight_of(viewer, creature)
            found.append(viewer)
            if not quiet:
                viewer.msg(f"You notice {creature.get_display_name(viewer, command_narration=True)} in the distance.")
    return found


def seen_by_anyone(creature, excluding=None) -> bool:
    return any(viewer != excluding and can_see(viewer, creature) for viewer in watchers(creature))


def leave_spot(obj) -> None:
    """Take `obj` out of its spot; whoever is left alone there has no spot any more."""
    spot = spot_of(obj)
    if spot is None:
        return
    location = obj.location
    _set_spot(obj, None)
    remaining = members(location, spot)
    if tracks_sight(obj):
        remember_left(obj, remaining)
    for other in remaining:
        catch_sight_of(obj, other)
        catch_sight_of(other, obj)
    if len(remaining) == 1:
        _set_spot(remaining[0], None)


def join(group: list, target) -> None:
    """Put everyone in `group` in `target`'s spot, making one if it has none."""
    spot = spot_of(target)
    if spot is None:
        spot = uuid.uuid4().hex[:12]
        _set_spot(target, spot)
    for obj in group:
        if obj == target or spot_of(obj) == spot:
            continue
        leave_spot(obj)
        _set_spot(obj, spot)


def approach(creature, target) -> None:
    """`creature` and its party come up to `target`."""
    group = party(creature)
    target = on_the_ground(target)
    for obj in group:
        stop_watching(obj)
    join(group, target)


def step_away(creature) -> None:
    """`creature` and its party move off on their own."""
    group = party(creature)
    for obj in group:
        stop_watching(obj)
        leave_spot(obj)
    if len(group) > 1:
        join(group[1:], group[0])


def arrive(obj) -> None:
    """`obj` has just come into a room: it comes in with its party, if any of it is here."""
    _set_spot(obj, None)
    stop_watching(obj)
    obj.attributes.remove(SIGHTED, category=CATEGORY)
    obj.attributes.remove(LEFT, category=CATEGORY)
    if not uses_spots(obj.location):
        return
    present = [other for other in companions(obj) if other.location == obj.location]
    if present:
        join([obj], present[0])


APPROACH_MINUTES = 3
