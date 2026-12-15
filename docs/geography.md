# Geography and travel

The world map is drawn only at region level; the rooms players walk through are
generated the first time anyone gets there (`world/geography`).

## Scales

| scale | size | what it is | where |
|---|---|---|---|
| region | 3-mile hex | biome + distinctive feature, drawn by hand | `HexTile` (terrain = biome, `db.feature`), `worldmap.py` |
| area | 1-mile cell | an outdoor room (`Area`), generated on first visit | `places.py` |
| local place | inside an area | cave, thicket, tide pools... (`LocalPlace`), may nest | `places.py` |

Cells are a flat-top hex grid in axial coordinates, one mile between neighbouring
centres. Seven cells (a centre and its six neighbours) make one region; these flowers tile
the plane, so regions form a hex grid of their own (rotated ~19 degrees, invisible to
players). `lattice.py` has the maths: `region_of(cell)`, `region_center(region)`,
`cell_position(cell)` in miles (x east, y north), compass bearings, and
`next_cell_along(start, current, bearing)`, which keeps a straight compass line across the
hex grid: going east alternates north-east and south-east steps.

Players never see hexes. They read compass directions and what lies on the horizon.

## Areas

`ensure_area(cell)` returns the area at a cell, generating it if needed (None off the map
or in the sea). Areas are shared by everyone and permanent. An area takes its biome's
static temperature. The region's feature appears in the area at the region's centre,
which is named after it.

Exits between areas are created when someone first walks that way (`connect`), named by
compass direction (north, northeast, ...), and cost the effort of the land they lead into.

Local places sit inside an area (`parent_id`), entered through an exit named after them
(`cave`, `enter cave`) and left with `out`. Caves are dark and keep 10 C; outdoor ones
(`OutdoorLocalPlace`) share the sky and the area's temperature.

## Generation

`generator.py`: `build_context(cell)` gathers what a generator needs (biome, region, the
feature if this is the centre cell, the nearest neighbouring lands of other biomes and
their compass direction). A generator turns it into an `AreaDraft` (name, description,
local places). `TemplateGenerator` uses the biome tables in `biomes.py`, seeded by the
cell so results are stable. A local LLM will replace it behind the same `draft(context)`.

## Travel

Time and effort live in the move, not in `travel`. An `AreaExit` (the mile between two
neighbouring areas) has the `tiredness_cost` and `travel_minutes` of the land it leads
into (`20 game minutes x biome pace`; a mile of plains is ~3.3 real minutes at the 6x
clock). `travel_seconds(mover)` adjusts that for gait (limping, crawling), x0.75 riding,
x0.8 along a way the mover already knows. Typing a direction there starts a `Walk`
action (`docs/actions.md`) that moves you when the time is up; a journey (`Travel`) is a
series of those walks. Moving any other way, resting, passing out or starting another
action ends it. Exits with no `travel_minutes` (into a cave, old hand-built rooms) are
crossed at once.

- `travel <direction>`: keep the compass bearing until the land changes biome.
- `travel <land>` (`mountains`, `forest`, `coast`...): make for the nearest region of it.
- `travel to <place>`: follow remembered ways to a known area (shortest known path).
- `travel`: current journey and known places. `stop` halts (it stops any action).

## Close by and far off

An area is a mile across, so being in it is not being together. Everyone in it sees and
hears what goes on there, but touching (get, give, put, lead, mount, feed, fill, light,
kill...) needs a *spot* (`proximity.py`): a label shared by things that have met.

- A spot exists only while two or more things share it; whoever is left alone in it
  goes back to no spot.
- `approach <target>` (an action of `APPROACH_MINUTES`) brings you and your party (what
  you lead or ride, pets following you) into the target's spot, making one if needed.
  `step away` moves you off; leaving the area or picking the last thing up dissolves it.
- Dropping something puts it in a spot with you; walk off and it is lost to sight.
- Throwing something across the area leaves it with no spot, but you keep it in sight
  until you move, change spot or start something that takes time (approaching it is
  fine).
- Small things (`Item`, `conspicuous = False`) are seen only from their own spot; an item
  lying with no spot is hidden from everyone. Creatures and large things are seen across
  the area. This goes through `ObjectParent.access` for the `view` and `search` locks,
  so listing and searching both respect it.
- `look` in an area lists "Here with you" and "In the distance" (grouped by spot); small
  things you are by show under "You see".
- An unminded animal at a spot drifts off on its own when it wanders.
- Creatures can be lost to sight too, per onlooker (attribute `lost_sight` on the viewer,
  cleared when the viewer enters an area). When an animal wanders, each onlooker who
  isn't by it may lose it: `elusiveness` (hare 0.7, deer 0.35, dog 0.15, horse 0.03) x
  `cover` (forest 1.0, open land 0.5).
- Wild animals (`wild`, `alertness`) take fright at people (`frightens_wildlife`): when
  someone comes into the area, every time they look about (their wander tick), and when
  someone tries to approach them. Noticing is `alertness` x distance (1.0 close by or
  being approached, else `sight`: open 0.6, forest 0.25) x the person's `concealment`
  (1.0 for now; stealth, part of hunting, will lower it). A frightened animal runs: the
  `Flee` action steps it away and, a minute later, rolls slipping out of sight with four
  times the usual chance. Approaching a wild animal that notices you fails.
- `search [for <thing>]` (a `Seek` of ten minutes) looks for things out of sight in the
  area: 50% each on open land, 25% in forest, +10% per level of the `searching` skill.
  Finding a thing puts you by it; finding a creature only brings it back into sight
  (wary ones are harder: x(1 - elusiveness/2)). Too dark, no search.
- Rooms without `uses_spots` (hand-built rooms, caves, indoors) keep everything within
  reach. Commands check reach with `Command.within_reach(*objs)`.

## Looking out

`look <direction>` in an area describes the next mile that way (`view.py`): the land
(`Biome.view`), the region's feature if that mile is a region centre, the name of the
place if the looker has been there, and the first different land within three miles
("Farther off, mountains rise."). North and south look into one neighbouring cell, the
diagonals into the nearest one, east and west into the two cells they fall between
(told apart when they differ). Forests (`open_sight=False`) hide the view; so does the
dark.

Characters remember every way they walk between areas (`memory.py`, attribute
`known_routes`); other players' discoveries are not theirs.

Builders: `@worldmap` creates the starter map (`STARTER_MAP`, 19 regions around the plains
at 0,0), `@worldmap/go` steps into the starting area. For tests,
`world.actions.action.TIME_SCALE` shortens legs (and every other action).
