# Geography and travel

The world map is drawn only at region level (`atlas.py`: 91 regions; `@worldmap` creates the
missing ones, `@region` shows the map and redraws a region); the rooms players walk through are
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

The feature has to be noticed (`noticing.py`): untrained in `wilderness`, 65% x perception each
time one walks in, from novice on always. Until then the area goes by an ordinary name and
doesn't mention it; `search` finds it too. From a mile off only a novice, or someone who
knows it, makes it out. A burning campfire shows from the next area as smoke or a glow.

New characters begin at the middle of the map (`starting_area`), and a new database gets its
map at the first start.

Local places sit inside an area (`parent_id`), entered through an exit named after them
(`cave`, `enter cave`) and left with `out`. Caves are dark and keep 10 C; outdoor ones
(`OutdoorLocalPlace`) share the sky and the area's temperature. A kind of place can have others
`inside` it (a cave, a passage, a chamber).

## Generation

`generator.py`: `build_context(cell)` gathers what a generator needs (biome, region, the
feature if this is the centre cell, the nearest neighbouring lands of other biomes and
their compass direction). A generator turns it into an `AreaDraft` (name, description,
local places). `TemplateGenerator` uses the biome tables in `biomes.py`, seeded by the
cell so results are stable. A local LLM will replace it behind the same `draft(context)`.

## Hunting and snares

`world/creatures/hunting.py`. A round of `Hunt` is 20 minutes looking for tracks; the
chance of game is the region's density (`small_game`, `big_game`) x 0.12 (hare) or 0.05
(deer) x perception x (1 + skill / 2). Then 9 minutes of stalking, with the hunter's
`concealment` at 0.6, down to 0.24 for a master; the animal gets one look at them. If it
notices nothing, the strike hits with 0.15 + 0.15 x skill, times the weapon's
`hunting_power`, the size of the target and the hunter's agility. Each kill takes 5% (small)
or 15% (big) off the region's game, which grows back in full over 60 or 150 days.
A carcass is butchered into meat (1.2 kcal a gram) and a hide with something sharp.
Tools, weapons and hide clothes are recipes in `world/making.py` (each with its `materials`); a
bow or a sling (`ammunition`) strikes from afar, `throw <item> at <animal>` and
`shoot <animal>` use `hunting.hurl_at`.
Raw hides are tanned (`Tan`) before they make clothes, see `docs/woodwork.md`
for trees, timber and building.

Snares (`world/creatures/snares.py`) are worked out when checked: each hour they stood is a
chance of 0.012 x small game x (1 + skill / 2), shared by the snares of the area (divided by
the square root of their number).

## Memory

`world/geography/memory.py` keeps what each person remembers of the land: ways walked, fresh
water, marks and small things left lying (`proximity.left_behind`). A memory lasts
10 game days (untrained), 30 (novice) or 120 (journeyman in `wilderness`) x perception; a
master forgets nothing. Each time it is renewed, by walking the way or seeing the thing
again, it lasts that much longer, up to 10 times; water and marks last three times as long.
Walking practises `wilderness`, new ways far more than known ones.

## Travel

Time and effort live in the move, not in `travel`. An `AreaExit` (the mile between two
neighbouring areas) has the `tiredness_cost` and `travel_minutes` of the land it leads
into (24 game minutes x biome `pace`: 2.5 mph on plains, 1.25 in forest and hills, 0.6 in
mountains and marsh; a mile of plains is 4 real minutes at the 6x clock). `travel_seconds(mover)` adjusts that for gait (limping, crawling), x0.75 riding,
x0.8 along a way the mover already knows. Typing a direction there starts a `Walk`
action (`docs/actions.md`) that moves you when the time is up; a journey (`Travel`) is a
series of those walks. A party goes at the pace of its slowest (`Walk.party_seconds`), and animals
that wander off on their own take their time too. Moving any other way, resting, passing out or starting another
action ends it. Exits with no `travel_minutes` (into a cave, old hand-built rooms) are
crossed at once.

- `pace slow|steady|forced` (`world/geography/pace.py`) multiplies the time of a mile (1.35,
  1, 0.7), its strain (0.6, 1, 1.9) and what it burns an hour (0.65, 1, 1.7). Going slowly
  also hides you better and notices more game.
- A direction (`north`, `ne`, `sw`...) out in the open walks one mile into the
  neighbouring area, making the way there if nobody has gone before (`CmdStep`; an
  existing exit takes precedence). Areas are six-sided with flat north and south sides,
  so there is no neighbour due east or west: the player is told the two slanting ways.
  The progress bar shows at once, right after "You head off north." and how long the
  mile will take ("It will take about 25 minutes (4 min real time).").
- `look` names where each way leads once you have walked it ("north (to Rocky Slope)").
- `travel <direction>`: keep the compass bearing until the land changes biome.
- `travel <land>` (`mountains`, `forest`, `coast`...): make for the nearest region of it.
- `travel to <place>`: follow remembered ways to a known area, the quickest known way
  (`known_path` weighed by `leg_minutes`). Only walking a way remembers it; being moved
  (teleported) doesn't.
- Marks (`world/geography/marks.py`): `mark spring as base` names something in the area
  for you alone; `mark here as base` (or `mark base`) marks what lies by you, or leaves a
  `Marker` at your feet that only you can see. `mark` lists them, `unmark` forgets one.
  `travel base` (or `travel to base`) takes the quickest known way to the mark's area and
  walks up to what was marked; marks are checked before directions, lands and places.
- On a heading or toward a land, a smaller place never come upon before (a cave, a hollow)
  stops the journey, as does a bad fall on any journey; `travel on` takes it up again.
- `travel`: current journey, known places and your marks. `stop` halts (it stops any
  action). Long journeys stop for rest breaks when the traveller tires.

## Hiding

`hide` (5 minutes) makes a person `elusive` like a wary animal (`hiding.py`): 0.6 + 0.12 x
`stealth`, times the cover of the land. Each onlooker who misses them loses sight of them and may
notice them again later. Moving, talking or setting to work gives them away.

## Close by and far off

An area is a mile across, so being in it is not being together. Everyone in it sees and
hears what goes on there, but touching (get, give, put, lead, mount, feed, fill, light,
kill...) needs a *spot* (`proximity.py`): a label shared by things that have met.

- A spot exists only while two or more things share it; whoever is left alone in it
  goes back to no spot.
- `approach <target>` (an action of `APPROACH_MINUTES`) brings you and your party (what
  you lead or ride, pets following you) into the target's spot, making one if needed.
  `step away` moves you off; leaving the area or picking the last thing up dissolves it.
- Dropping something puts it in a spot with you; walk off and only you
  remember where it lies (attribute `left`, shown "In the distance: firewood (4)"),
  until you leave the area or someone takes it.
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
- Animals (`elusiveness` > 0, alive) have to be noticed. Each onlooker that
  `tracks_sight` (people) keeps the ids it has made out (attribute `sighted`), cleared
  when it enters an area. People are always seen (until stealth).
- Noticing (`proximity.notice_chance`) = perception x distance (1.0 close by or being
  approached, else `sight`: open 0.9, forest 0.5) x visibility (1 - elusiveness x cover,
  times `concealment`), capped at 0.98. Elusiveness: hare 0.7, deer 0.35, dog 0.15,
  horse 0.03; cover: forest 1.0, open land 0.5. So a horse on the plains is seen 88% of
  the time at a look, a hare in a forest 15%.
- Onlookers roll on coming into an area (each animal there), when an animal comes in,
  on each animal's behaviour tick and on their own wildlife tick (every 30 game minutes).
  Stepping away from something keeps it in sight.
- When an animal wanders, each onlooker not by it may lose it: elusiveness x cover /
  perception. Wild animals keep to their area and just slip away.
- An animal that flees may run into a neighbouring area instead of just out of sight: those
  who see it learn which way, and it stays there two hours (`stay_until`) to be found again.
- Wild animals (`wild`) take fright at people (`frightens_wildlife`) they notice, with
  the same chance from their own perception: when someone comes into the area, when they
  look about, and when someone tries to approach them. A frightened animal runs: the
  `Flee` action steps it away and, a minute later, rolls slipping out of sight with four
  times the usual chance. Approaching a wild animal that notices you fails.
- `search [for <thing>]` (a `Seek` of ten minutes) looks for things out of sight in the
  area: 50% each on open land, 25% in forest, +10% per level of the `searching` skill.
  Finding a thing puts you by it; finding a creature only brings it back into sight
  (wary ones are harder: x(1 - elusiveness/2)); perception multiplies the chance. Too
  dark, no search.

## Foraging the land

`world/geography/forage.py`. With no builder-placed forage Resource in it, an area is
foraged off the land (`Area.land_forage`):

- Its quality is the region's `forage_quality` (HexTile, else the biome's `forage`:
  forest 3, plains and hills 2, marsh 2, mountains 1, beach 0.5, sea 0). It rounds to a
  tier 1 to 3 for the chance and the calories; below 0.5 there is nothing edible.
- What turns up is one of the biome's `forage_yields` (plains: wild berries, wild onions;
  forest: hazelnuts, mushrooms, wild berries; ...).
- An area gives 4 x quality finds (forest 12, plains 8, mountains 4) before it is picked
  clean; what was taken grows back over 48 game hours (attributes `used` and `since`,
  category "forage", on the area).

## Finding firewood and water

`world/geography/finds.py`. `search for firewood` (or wood, sticks, deadwood...) and
`search for water` (or stream, creek, spring...) look to the land itself rather than for
something lost; both can be felt for in the dark at half the chance (lost things need
light). Chances add +10% per level of `searching`.

- Firewood comes from the area's `land_wood` (same model as forage): the region's
  `wood_quality` (tile, else the biome's `wood`: forest 3, hills 1.5, plains, mountains
  and beach (driftwood) 1, marsh 0.5), 4 x quality finds, back over 96 game hours. A
  find is 1 to quality pieces; chance 30% + 20% per tier above 1. Pieces go to free
  hands, the rest at your feet.
- Water: the region's `water_quality` (tile, else the biome's `water`: marsh 3, forest
  and mountains 2, hills 1.5, plains 1, beach 0.3), or 3 where the region's feature is
  water (creek, spring, pool, river, waterfall, ford, stream). Below 0.5 there is none.
  Chance 15% + 20% per tier above 1. Finding it makes a `WaterSource` (named from the
  biome's `water_sources`: a creek, a brook, a spring...) that stays in the area, seen by
  everyone, and never runs dry. One per area.

## Wild game

`world/creatures/wildlife.py`. Wild animals (Hare, Deer) are not kept in the world: they
turn up when someone comes upon them and are deleted once nobody has them in sight,
unless dead, led or ridden. They live off the land: no metabolism (hunger, thirst, body
heat).

- Each region's HexTile holds `forage_quality` (unset: the biome's `forage`, 0 to 3),
  `small_game` (its own forage) and `big_game` (the average forage of the region and its
  neighbours). `survey_game()` (run by `seed_starter_map`) stores them; builders can
  change them on the tile.
- On the same tick something may come after them (`predators.py`): wolves in packs or a bear,
  by the biome's `predators` and the region's big game, more at night, with blood or raw meat
  about, much less by a fire. The leader's `Prowl` action watches every 3 game minutes, comes
  closer when `boldness` allows, then attacks a round a minute until its prey is gone, its
  `courage` fails or it is dead. They are not kept once they leave.
- Every 30 game minutes (a ticker per person, id "wildlife"), a person out in an area
  looks about and may come upon game: big game first, at `big_game` x 0.03, then small
  game at `small_game` x 0.08, both x perception x `game_seeking` (1.0; hunting will
  raise it). The species comes from the biome's `big_game` / `small_game`. At most three
  wild animals per area.
- The animal turns up in the distance seen by its finder ("You notice a hare in the
  distance."); others may notice it, and it may take fright straight away.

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
