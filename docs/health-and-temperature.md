# Health and temperature

## Health: conditions, not hit points

A creature has no hit points. It carries a set of **conditions**, each on the whole body
or on one body part (`world/health`). A condition type is data: a `ConditionType` with
ordered `Stage`s. Each stage has

- `label`: what the sufferer feels, listed by `status`;
- `onset` / `easing`: told when the condition gets worse into this stage, or better back to it;
- `effects`, read by the systems they concern:
  - `per_hour`: needs added each game hour (`{"tiredness": 1.0, "thirst": 3.0}`);
  - `movement_factor`: multiplies the effort of moving;
  - `unconscious`: knocks the creature out (it cannot stand or walk) until the stage passes;
  - `lethal`: kills on the next tick.

Whatever causes a condition owns its progression and calls
`creature.health.set_stage(key, stage_or_None, part=None)`. Treatment is whatever moves
the cause back: for hypothermia, warmth. Register new condition types with
`world.health.register(...)`, next to the system that drives them.

A shared `TICKER_HANDLER` subscription calls every living creature every 10 game minutes
(`at_metabolism_tick`, which runs `metabolism_tick(hours)`): needs,
then body heat, then conditions. A creature's `metabolism` (default 1.0) does not change the
tick: it multiplies hunger and thirst and the heat the body produces.

## Temperature

There is no climate yet: each room has a static air temperature in degrees Celsius
(`room.temperature`, default 20, set with `@temperature <celsius>`). A burning campfire adds
its `heat` (10 degrees) to the place it burns in. Players never see numbers: the room
mentions the air unless it is mild ("It is freezing here."), and `status` shows the air
and how the body feels: chilly, comfortable or warm while it copes; cold or hot when it is
losing or gaining heat (freezing or sweltering when 10+ degrees beyond what it copes with). `@temperature` shows builders the numbers.

### Body heat

Every creature has a core temperature (37 C, `creature.thermal.core`). The body holds it
steady while the air stays inside its **comfort band**, by shivering or sweating:

    comfort = thermoneutral - 8 * insulation - heat production
    heat production = activity heat * metabolism + 6 * (metabolism - 1)
    band    = comfort - 8  ..  comfort + 6

- `thermoneutral`: the air a bare body lying still feels neutral in (28 C for people).
- `insulation` (clo): natural fur (`natural_insulation`: dog 2.5, horse 3.0) plus clothing,
  averaged over the skin by each body part's `area`.
- activity heat: lying down 0, standing about 2, walking since the last tick 8.
- Starving (hunger 70+) halves the cold side of the band (nothing to burn for shivering);
  parched (thirst 70+) halves the hot side (nothing to sweat).

Outside the band the core drifts 0.08 C (cold) or 0.05 C (heat) per game hour for each
degree beyond the band, divided by the body's thermal inertia, (mass / 60 kg)^(1/3): heat is
held by mass and lost through skin, so a 25 kg dog drifts ~1.3x as fast as a person and a
500 kg horse ~0.5x. Inside it, the core recovers 0.5 C per hour, faster the warmer the
air (a fire). Rough figures for a person:

| situation | result |
|---|---|
| naked, standing, 20 C | comfortable |
| naked, standing, 0 C | shivering after ~1.5 h, unconscious after ~6 h, dead after ~9 h |
| full winter clothes (2.2 clo), standing, 0 C | fine |
| unconscious at 27 C core, by a fire | comes to in ~2 h, warm through in ~8 h |

### Stages

| condition | core | stage | effects |
|---|---|---|---|
| hypothermia | < 35 | mild | shivering: +1 tiredness, +0.5 hunger per hour |
| | < 32 | moderate | +2 tiredness, +1 hunger per hour, moving costs x1.5 |
| | < 28 | severe | unconscious |
| | <= 24 | fatal | dies |
| hyperthermia | >= 38.5 | heat exhaustion | +2 tiredness, +3 thirst per hour, moving costs x1.3 |
| | >= 40.5 | heat stroke | unconscious |
| | >= 43 | fatal | dies |

### Clothing

Wearable items have `insulation` (clo, for the parts they cover) and a `wear_layer`: base
(next to the skin), mid or outer. Each slot takes one item per layer; layers go on from the
inside out and come off from the outside in. Looking at a garment tells how warm it is.

| typeclass | location | layer | clo |
|---|---|---|---|
| Shirt | upper body | base | 0.3 |
| Sweater | upper body | mid | 0.9 |
| Coat | upper body | outer | 1.6 |
| Trousers | legs | mid | 0.6 |
| HeadItem | head | outer | 0.6 |
| HandsItem | hands | outer | 0.8 |
| FeetItem | feet | outer | 0.8 |
