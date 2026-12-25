"""Travelling across the land."""

import re

from evennia import CmdSet, search_object
from evennia.commands.cmdhandler import CMD_NOMATCH
from evennia.utils.utils import list_to_string, string_suggestions
from evennia.commands.default.general import CmdLook as DefaultCmdLook

from commands.command import Command
from commands.spans import start_for

from .biomes import biome_named
from .lattice import COMPASS, Hex, angle_between, bearing, cell_position, region_center, region_of, step_name
from .memory import known_path, known_routes, leg_minutes
from . import marks as marking
from .places import Area, area_at, connect, ensure_area
from typeclasses.exits import set_off
from world import gameclock
from world.actions import ActionFailed

from . import proximity
from .approach import Approach
from .finds import land_find_for
from .pace import CmdPace
from .search import Search
from .speech import CmdHide, CmdShout, CmdWhisper
from .view import cells_toward, view_toward
from .travel import Blocked, begin, current_journey, go_on, nearest_region_of, parse_direction
from .worldmap import draw_map, region_biome, region_feature, seed_world_map, set_region


class CmdTravel(Command):
    """Travel across the land, mile after mile, until you get there.

    Usage:
      travel <mark>           go back to a spot you marked (see `mark`)
      travel <direction>      keep going until the land changes
      travel <land>           make for the nearest mountains, forest, coast...
      travel on               go on after stopping at something on the way
      travel to <place>       follow a way you know to a place you have been
      travel                  where you are heading, and the places you know

    Going to a mark or a place you know takes the quickest way you remember.

    To walk just one mile, type the direction (north, ne, sw...).

    Directions: north, northeast, east, southeast, south, southwest, west,
    northwest (or n, ne, e, ...). Travelling takes time and effort; type
    `stop` to halt.
    """

    key = "travel"
    aliases = ["journey"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        args = self.args.strip().lower()
        if not args:
            return self.show_status()

        here = caller.location
        if not isinstance(here, Area):
            return caller.msg("You need to be out in the open to travel.")

        if args == "on":
            if not go_on(caller):
                caller.msg("You were not on your way anywhere.")
            return

        named = args[3:].strip() if args.startswith("to ") else args
        mark = marking.find(caller, named)
        if mark:
            return self.travel_to_mark(*mark)
        if args.startswith("to "):
            return self.travel_to(named)

        direction = parse_direction(args)
        if direction:
            return self.start(
                f"$You() $conj(set) off {direction}.",
                mode="heading",
                heading=float(COMPASS[direction]),
                direction=direction,
                start_cell=here.cell_key,
                start_biome=here.biome_key,
            )

        biome = biome_named(args)
        if biome:
            if not biome.passable:
                return caller.msg(f"You can't walk into {biome.plural}.")
            if here.biome_key == biome.key:
                return caller.msg(f"You are already in {biome.plural}.")
            region = nearest_region_of(biome, Hex.from_key(here.region_key))
            if region is None:
                return caller.msg(f"You know of no {biome.plural.removeprefix('the ')} anywhere near.")
            return self.start(
                f"$You() $conj(set) off toward {biome.plural}.",
                mode="biome",
                target_biome=biome.key,
                target_region=region.key(),
            )

        return self.travel_to(args)

    def travel_to(self, name):
        caller = self.caller
        here = caller.location
        places = self.known_places()
        matches = [area for area in places if name in self.called(area).lower()]
        if not matches:
            return caller.msg(f"You don't know any place called '{name}'.")
        if any(area == here for area in matches):
            return caller.msg("You are already there.")
        paths = [(path, area) for area in matches if (path := self.quickest_path(area))]
        if not paths:
            return caller.msg("You don't remember a way there from here.")
        path, area = min(paths, key=lambda item: self.path_minutes(item[0]))
        self.start(f"$You() $conj(set) off toward {self.called(area)}.", mode="path", path=path, target_name=self.called(area))

    def called(self, area) -> str:
        return area.get_display_name(self.caller, command_narration=True)

    def quickest_path(self, area):
        return known_path(self.caller, self.caller.location, area, cost=leg_minutes)

    def path_minutes(self, path) -> float:
        stops = [self.caller.location.id, *path]
        return sum(leg_minutes(a, b) for a, b in zip(stops, stops[1:]))

    def travel_to_mark(self, name, mark):
        caller = self.caller
        area = marking.area_of(mark)
        target = marking.target_of(mark)
        if area is None:
            return caller.msg(f"The place you marked as {name} is gone.")
        if area == caller.location:
            if target is None or target.location != area or proximity.together(caller, target):
                return caller.msg("You are already there.")
            try:
                caller.actions.start(Approach, target_id=target.id)
            except ActionFailed as failed:
                return caller.msg(str(failed))
            return self.send_room_message("$You() $conj(head) toward $you(target).", mapping={"target": target})
        path = self.quickest_path(area)
        if not path:
            return caller.msg("You don't remember a way there from here.")
        self.start(
            f"$You() $conj(set) off toward {name}.",
            mode="path",
            path=path,
            target_name=name,
            approach_id=target.id if target else None,
        )
        caller.msg(f"It will take {gameclock.describe_span_and_real(self.path_minutes(path) * 60)} at a walk.")

    def start(self, announcement, **plan):
        caller = self.caller
        if getattr(caller, "is_unconscious", False):
            return caller.msg("You are out cold.")
        try:
            begin(caller, **plan)
        except Blocked as blocked:
            return caller.msg(str(blocked))
        self.send_room_message(announcement)

    def known_places(self) -> list:
        places = []
        for area_id in known_routes(self.caller):
            found = search_object(f"#{area_id}")
            if found:
                places.append(found[0])
        return places

    def show_status(self):
        caller = self.caller
        journey = current_journey(caller)
        lines = []
        if journey:
            if journey.mode == "heading":
                lines.append(f"You are travelling {journey.direction}.")
            elif journey.mode == "biome":
                lines.append(f"You are making for {biome_named(journey.target_biome).plural}.")
            else:
                lines.append("You are following a way you know.")
        else:
            lines.append("Travel where? Try: travel north, travel mountains, travel to <place>.")
        names = sorted({self.called(area) for area in self.known_places()})
        if names:
            lines.append("Places you know: " + ", ".join(names) + ".")
        marked = sorted(marking.marks(caller))
        if marked:
            lines.append("Your marks: " + ", ".join(marked) + ".")
        caller.msg("\n".join(lines))


class CmdLook(DefaultCmdLook):
    """Look at your surroundings, at something, or out over the land.

    Usage:
      look
      look <obj>             or look at <obj>
      look <direction>      out in the open: what lies that way

    Directions: north, northeast, east, southeast, south, southwest, west,
    northwest (or n, ne, e, ...).
    """

    def func(self):
        caller = self.caller
        self.args = re.sub(r"^\s*at\s+", " ", self.args)
        direction = parse_direction(self.args.strip().lower())
        location = caller.location
        if not direction or not isinstance(location, Area):
            return super().func()
        vision = getattr(caller, "vision", None)
        if vision is not None and (not vision.can_see or location.light.level < vision.light_threshold):
            return caller.msg("It's too dark to see that far.")
        caller.msg(view_toward(location, direction, caller))


class CmdApproach(Command):
    """Go up to someone or something you can see out here.

    Usage:
      approach <target>

    Out in the open, people, animals and things can be some way off: you see
    them, but you must come up to them to hand them something, take hold of
    them or pick them up. Coming up takes a few minutes.
    """

    key = "approach"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if not self.args.strip():
            return caller.msg("Approach whom or what?")
        found = caller.search(self.args.strip(), quiet=True)
        if not found:
            return caller.msg(f"You don't see {self.args.strip()}.")
        target = next((obj for obj in found if not proximity.together(caller, obj)), found[0])
        if target == caller:
            return caller.msg("You are already by yourself.")
        if not proximity.uses_spots(caller.location):
            name = self.get_display_name(target)
            return caller.msg(f"{name[0].upper()}{name[1:]} is right here.")
        try:
            caller.actions.start(Approach, target_id=target.id)
        except ActionFailed as failed:
            return caller.msg(str(failed))
        self.send_room_message("$You() $conj(head) toward $you(target).", mapping={"target": target})


class CmdStepAway(Command):
    """Step away from whoever and whatever you are by.

    Usage:
      step away
    """

    key = "step away"
    aliases = ["move away", "back away"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        if proximity.spot_of(caller) is None:
            return caller.msg("There is nobody and nothing close by you.")
        proximity.step_away(caller)
        self.send_room_message("$You() $conj(step) away.")


class CmdSearch(Command):
    """Search the area for something you have lost sight of, or for what the
    land gives.

    Usage:
      search
      search [for] <thing>
      search for firewood
      search for water
      search for stones, search for fibres
      search for <thing> <time>     search for firewood 2h, search until dusk

    Out in the open, small things left lying apart are soon lost to sight. A
    search takes about ten minutes; open land makes it easier than forest. If
    you find something you end up right by it. Firewood and fresh water come
    from the land itself, more of them where it is rich; you can feel about for
    them even in the dark, though it is harder. Given a time you keep searching
    until it is up, or until you find what you lost; firewood you go on
    gathering, piling it at your feet when your hands are full.
    """

    key = "search"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        wanted, seconds = gameclock.split_span(self.args)
        if wanted.lower().startswith("for "):
            wanted = wanted[4:].strip()
        if wanted and land_find_for(caller.location, wanted) is None:
            in_sight = caller.search(wanted, quiet=True)
            if in_sight and in_sight[0] != caller:
                return caller.msg(f"You can see {self.get_display_name(in_sight[0])} from here.")
        if wanted and land_find_for(caller.location, wanted) is not None:
            visible = caller.search(wanted, candidates=caller.location.contents, quiet=True)
            source = next((obj for obj in visible if obj.is_typeclass("world.physical.liquid.WaterSource", exact=False)), None)
            if source:
                return caller.msg(f"You can see {self.get_display_name(source)} from here.")
        target = f" for {wanted}" if wanted else ""
        start_for(self, Search, f"$You() $conj(start) searching the area{target}.", seconds, looking_for=wanted)


class CmdStep(Command):
    """Walk one mile in a direction, into the next area, where there is no way yet.

    Out in the open you can head off any of the six ways to a neighbouring area, even
    where nobody has gone before. The land lies in six-sided miles, so there is no way
    due east or west: go northeast or southeast (northwest or southwest) instead.

    This is the "no command matched" system command: exits (and every other command)
    come first, so it only runs when a direction has no exit yet. Anything else gets
    Evennia's usual "not available" answer.
    """

    key = CMD_NOMATCH
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        typed = self.args.strip()
        direction = parse_direction(typed.lower())
        here = caller.location
        if direction is None:
            return caller.msg(self.not_available(typed))
        if not isinstance(here, Area) or here.cell is None:
            return caller.msg("You can't go that way.")
        ahead = cells_toward(here.cell, direction)
        if len(ahead) != 1 or angle_off(here.cell, ahead[0], direction) > STEP_TOLERANCE:
            sideways = " or ".join(step_name(here.cell, cell) for cell in ahead)
            return caller.msg(f"There's no way due {direction} from here; go {sideways}.")
        destination = ensure_area(ahead[0])
        if destination is None:
            return caller.msg("You can't go that way.")
        if not hasattr(caller, "actions"):
            return caller.msg("You can't go that way.")
        set_off(caller, connect(here, destination))

    def not_available(self, typed: str) -> str:
        message = f"Command '{typed}' is not available."
        cmdset = getattr(self, "cmdset", None)
        suggestions = (
            string_suggestions(typed, cmdset.get_all_cmd_keys_and_aliases(self.caller), cutoff=0.7, maxnum=3)
            if cmdset is not None
            else []
        )
        if suggestions:
            return f"{message} Maybe you meant {list_to_string(suggestions, endsep='or', addquote=True)}?"
        return f'{message} Type "help" for help.'


STEP_TOLERANCE = 20


def angle_off(origin, cell, direction: str) -> float:
    return angle_between(bearing(cell_position(origin), cell_position(cell)), COMPASS[direction])


class CmdWorldMap(Command):
    """Set up the world map and go to its first area.

    Usage:
      @worldmap          create the regions that are missing (safe to repeat)
      @worldmap/go       also step into the area at the centre of the map
    """

    key = "@worldmap"
    locks = "cmd:perm(Builder)"
    help_category = "Building"

    def func(self):
        caller = self.caller
        count = seed_world_map()
        start = area_at(region_center(Hex(0, 0))) or ensure_area(region_center(Hex(0, 0)))
        caller.msg(f"The world map has {count} regions. The starting area is {start.key} ({start.dbref}).")
        if "go" in self.switches:
            caller.move_to(start, move_type="teleport")


class CmdRegion(Command):
    """See the map of the world and draw its regions.

    Usage:
      @region                            the whole map; @ is where you are
      @region <q>,<r>                    what a region is
      @region <q>,<r> = <biome>[, <feature>]
      @region here = <biome>[, <feature>]

    Letters: - plains, f forest, n hills, M mountains, m marsh, . beach, ~ sea.
    Changing a region leaves the areas people have already been to as they are.

    Example:
      @region 3,-1 = forest, a fallen beech bridging a gully
    """

    key = "@region"
    aliases = ["@regions"]
    locks = "cmd:perm(Builder)"
    help_category = "Building"

    def func(self):
        caller = self.caller
        cell = getattr(caller.location, "cell", None)
        here = region_of(cell) if cell is not None else None
        if not self.args.strip():
            return caller.msg(draw_map(here) or "There is no map yet; see @worldmap.")
        region = here if self.lhs.strip().lower() == "here" else self.region_at(self.lhs)
        if region is None:
            return caller.msg("Which region? Give its coordinates, such as 3,-1, or 'here' out in the land.")
        if self.rhs is None:
            biome = region_biome(region)
            if biome is None:
                return caller.msg("That region isn't on the map.")
            return caller.msg(f"Region {region.q},{region.r}: {biome.key}, {region_feature(region) or 'no feature'}.")
        name, _comma, feature = self.rhs.partition(",")
        biome = biome_named(name)
        if biome is None:
            return caller.msg(f"There is no biome called '{name.strip()}'.")
        if not feature.strip() and not region_feature(region):
            return caller.msg("Every region needs a feature: @region <q>,<r> = <biome>, <feature>")
        set_region(region, biome.key, feature.strip() or None)
        caller.msg(f"Region {region.q},{region.r} is now {biome.key}, {region_feature(region)}.")

    @staticmethod
    def region_at(text: str) -> Hex | None:
        try:
            q, r = (int(number) for number in text.split(",")[:2])
        except ValueError:
            return None
        return Hex(q, r)


class CmdMark(Command):
    """Mark a spot to find your way back to it.

    Usage:
      mark <thing> as <name>     mark something here: mark spring as base
      mark here as <name>        mark where you stand (or mark <name>)
      mark                       list your marks
      unmark <name>              forget a mark

    Marking where you stand marks what lies by you; with nothing there you
    leave a mark at your feet that only you can see. `travel <name>` takes
    you back by the quickest way you remember. Marks are your own.
    """

    key = "mark"
    aliases = ["marks"]
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        args = self.args.strip()
        if not args:
            return self.list_marks()
        here = caller.location
        if not isinstance(here, Area):
            return caller.msg("You can only mark places out in the open.")
        thing_name, _, name = args.rpartition(" as ") if " as " in args else ("here", "", args)
        if "=" in args:
            thing_name, name = (part.strip() for part in args.split("=", 1))
        name = name.strip().lower()
        if not name:
            return caller.msg("Mark it as what?")
        if parse_direction(name) or biome_named(name):
            return caller.msg(f"'{name}' already means a direction or a kind of land; pick another name.")
        target = None
        if thing_name.strip().lower() not in ("here", "this spot", "spot"):
            target = caller.search(thing_name.strip())
            if not target:
                return
            if target.location != here or target.tags.has("living_being", category="living_state"):
                return caller.msg("You can only mark something that stays put here.")
        marked = marking.put_mark(caller, name, target)
        if isinstance(marked, marking.Marker):
            return caller.msg(f"You mark the spot where you stand as {name}.")
        caller.msg(f"You mark {self.get_display_name(marked)} as {name}.")

    def list_marks(self):
        caller = self.caller
        found = marking.marks(caller)
        if not found:
            return caller.msg("You haven't marked anywhere. Try: mark here as base.")
        lines = ["Your marks:"]
        for name in sorted(found):
            area = marking.area_of(found[name])
            target = marking.target_of(found[name])
            what = "" if target is None or isinstance(target, marking.Marker) else f"{target.key}, "
            lines.append(f"  {name}: {what}{area.get_display_name(caller, command_narration=True) if area else 'somewhere lost'}")
        caller.msg("\n".join(lines))


class CmdUnmark(Command):
    """Forget a mark.

    Usage:
      unmark <name>
    """

    key = "unmark"
    locks = "cmd:all()"

    def func(self):
        caller = self.caller
        found = marking.find(caller, self.args)
        if not self.args.strip() or not found:
            return caller.msg("You have no mark by that name.")
        marking.forget(caller, found[0])
        caller.msg(f"You forget the mark {found[0]}.")


class GeographyCmdSet(CmdSet):
    key = "geography"

    def at_cmdset_creation(self):
        self.add(CmdTravel())
        self.add(CmdMark())
        self.add(CmdUnmark())
        self.add(CmdStep())
        self.add(CmdLook())
        self.add(CmdApproach())
        self.add(CmdStepAway())
        self.add(CmdSearch())
        self.add(CmdWhisper())
        self.add(CmdShout())
        self.add(CmdHide())
        self.add(CmdPace())
        self.add(CmdWorldMap())
        self.add(CmdRegion())
