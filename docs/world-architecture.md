# World package layout

Game systems live in `world/`, one package per system. Each system follows the pattern in
`docs/architecture.md`: a handler (state in Attributes/Tags, no cached copies), a mixin that
exposes it through a `lazy_property`, hooks for reactions, and a cmdset for its commands.

```
world/
├── actions/       # Timed actions, one at a time, interruptible (docs/actions.md)
│   ├── action.py     # Action (persistent Script, progress prompt), ActionHandler, ActorMixin
│   ├── walk.py       # Walk: crossing an exit that takes time
│   ├── seek.py       # Seek: looking for something (forage, search, later hunting)
│   └── commands.py   # stop
├── body/          # Body plans (humanoid, quadruped, equine), parts, capabilities
│   ├── parts.py      # BodyPart, BodyPlan, capability names (grasp, walk, see, hear, eat)
│   ├── plans.py      # Plan registry: add new anatomies here
│   ├── handler.py    # BodyHandler (lose/restore, gait, wear slots) and BodyMixin
│   └── commands.py   # @sever, @restorebody
├── equipment/     # Holding, wearing, carrying and burden
│   ├── holding.py    # HolderMixin: grasping parts hold items; received items go to hand
│   ├── equipment.py  # WearerMixin: wear locations map to body wear slots
│   ├── burden.py     # BurdenMixin: carried weight tires (hands count double)
│   └── commands/     # get, drop, put/store, inventory, hold, equip/wear, unequip/remove
├── creatures/     # Creature base class and animals (Dog, Horse, Hare, Deer); fright, Flee, wild game
├── geography/     # Region map, generated areas and local places, travel (docs/geography.md)
│   ├── lattice.py    # Cells (1-mile hexes) and regions (3-mile, 7 cells); compass maths
│   ├── biomes.py     # Biome tables: temperature, pace, effort, text for generation
│   ├── worldmap.py   # Starter map; region biome and feature lookup
│   ├── generator.py  # AreaContext -> AreaDraft (TemplateGenerator; LLM later)
│   ├── places.py     # Area, LocalPlace, AreaExit; ensure_area, connect
│   ├── memory.py     # Ways a character remembers; shortest known path
│   ├── travel.py     # Travel action: a series of walks, area to area
│   ├── view.py       # look <direction>: the next mile and the land beyond
│   ├── proximity.py  # Spots: who and what is close enough to touch in an area
│   ├── approach.py   # Approach action
│   ├── search.py     # Search: a Seek for things lost to sight
│   ├── forage.py     # LandYield: food and deadwood an area yields, picked clean and growing back
│   ├── finds.py      # What a search turns up from the land: firewood, water
│   └── commands.py   # travel, @worldmap
├── health/        # Conditions instead of hit points (see docs/health-and-temperature.md)
│   ├── conditions.py # ConditionType and Stage: staged conditions as data, registry
│   └── handler.py    # HealthHandler (stages, effects, knock-out, lethal) and HealthMixin
├── light/         # Light sources burning fuel (torch, candle, lantern, campfire); light level
│   └── commands.py   # light, extinguish, build fire, feed
├── living/        # Life: metabolism (hunger, thirst, tiredness), food, abilities, vision, death
│   └── commands/     # eat, drink, rest, stand, status, builder commands
├── temperature/   # Air temperature of places and body heat of creatures
│   ├── ambient.py    # Room temperature plus heat from fires; air words
│   ├── thermal.py    # ThermalHandler: insulation, comfort band, core temperature
│   ├── conditions.py # Hypothermia and hyperthermia
│   └── commands.py   # @temperature
├── physical/      # Matter: weight, volume, containers, liquids (water, oil; kinds never mix)
│   └── commands/     # fill, empty
├── woodwork/      # Kinds of tree, cutting and splitting, building in stages (docs/woodwork.md)
├── making.py      # Recipes for things made by hand
├── gameclock.py   # In-game calendar and sunlight (see docs/game-time.md)
├── ingame_time.py # Scheduled sunrise/sunset announcements
├── hexmap.py      # Hex map data
└── utils.py       # Display-name wrappers, articles
```

Typeclasses in `typeclasses/` compose these mixins: `Object`/`Item` (weight, volume,
holdable), wearable and container items, rooms (sunlight), exits (movement cost), and
`Character`, a `Person` (a humanoid `Creature` with skills).

## Stacks and bundles
`typeclasses/stacks.py`, `world/equipment/stacking.py` and `tying.py`. Classes with `stackable = True`
join in the hands: a `Stack` is an object that contains the real things, so each keeps its own wood,
freshness or wear. `HeldItemsHandler` makes and grows it (`partner_for`, `stack_up`, `fit_grip`), and
it takes as many hands as its weight and bulk need. It exists only in the hands. A `Bundle` is tied
with cord or fibres, lasts anywhere and is worn on the `shoulders`.

Code that looks at loose things should go through `unpacked(things)` or `carried(creature)`, ask
`held_items.has_room_for(item)` rather than count free slots, and use `held_items.at_hand` for what
is ready to use.
