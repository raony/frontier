# Health and temperature

## Health: conditions, not hit points

A creature has no hit points. It carries a set of **conditions**, each on the whole body
or on one body part (`world/health`). A condition type is data: a `ConditionType` with
ordered `Stage`s. Each stage has

- `label`: what the sufferer feels, listed by `status`;
- `onset` / `easing`: told when the condition gets worse into this stage, or better back to it;
- `effects`, read by the systems they concern:
  - `per_hour`: needs added each game hour, in each need's units
    (`{"tiredness": 2.0, "thirst": 400}`: grams of water, kcal of food);
  - `abilities`: multiplies abilities (`{"endurance": 0.8, "agility": 0.6}`); every
    condition's factors multiply, down to a floor of 0.25 of the natural value;
  - `movement_factor`: multiplies the effort of moving;
  - `stupor`: hours of sleep owed it adds when trying to wake;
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

## Abilities weakened by conditions

Abilities (`world/living/abilities.py`) have a natural value and a current one: the natural
value times the `abilities` effects of every condition. Everything reads the current value
(`creature.strength`...), so a weakened body carries and holds less (strength), tires
faster on the move (endurance) and notices less game, food, wood and water (perception)
with no special rules. `abilities` tells the player which are "(weakened)".

## Needs

Needs (`world/living/metabolism.py`) are kept in real units and each drives a condition
(`world/living/conditions.py`), as core temperature drives hypothermia. People's figures
(60 kg); animals set their own hourly rates in `need_rates` and scale with body mass.

| need | unit | grows | eases | felt (labels) | condition |
|---|---|---|---|---|---|
| hunger | kcal short | 85/h, +4.5/kg/h at work | food, digested 500 kcal/h from a 2500 kcal stomach | hungry 300, very hungry 1500, starving 4000 | starvation: weak 50, gaunt 250, wasting 650, dying 1100 kcal/kg; dead at 1500 kcal/kg |
| thirst | grams of water short | 80/h, +5/kg/h at work | water, absorbed 800 g/h from a 1.2 L stomach | thirsty 1%, very 3%, desperately 6% of body weight | dehydration: mild 2%, moderate 5%, severe 10%, collapse 13%; dead at 15% |
| tiredness | strain of effort | effort of moving and work | 3/h standing, 8 + value/5 an hour resting or asleep | a bit tired 10, tired 25, very tired 45, exhausted 70, about to collapse 90 | exhaustion: worn 45, spent 70; collapses unconscious at 100 |
| sleep | hours owed | 1/h awake, 1.5/h at work | only sleeping: 2.5/h at night (20:00-6:00), 2/h by day | drowsy 16, sleepy 24, very sleepy 36, barely awake 48 | lack of sleep: 24, 36, 48; falls asleep where it is at 72 |

"At work" is a walk over open plains with nothing to carry (`exertion` 1.0). What a
creature is doing scales it, and the heat its body makes: foraging, searching 0.6, building
a fire 0.4, walking by the ground (forest 1.2, hills 1.5, marsh 1.7, mountains 1.8) times
the load (up to 2), riding 0.3 of that. At rest it is 0.

Food and water go into the stomach first and the body takes them in over hours. The
hunger and thirst labels are only the feeling: a stomach holding a meal (1000 kcal) or
600 ml of water stills it however short the body is, and it comes back as the
stomach empties. How far the body has really gone shows only through the condition's
signs (a dry mouth, a pounding head, weakness), never as a name. A full stomach takes no
more. `drink` drinks up to the whole deficit or as much as the
stomach holds; `sleep` needs some sleep owed (6), and by day you wake once below 8.
Asleep or out cold you notice nothing around you (no sights, no sounds, no `look`) and
the only command left is `wake` (`UnawareCmdSet`; out of character commands still work).

### Waking (`world/living/waking.py`)

- **At will** (`wake`, `stand`, or the time given to `sleep`): only with less than 24 hours
  of sleep owed. Worn out, you have to sleep some of it off first.
- **Discomfort**: while the body copes, thirst or hunger reaching "very", or feeling cold or
  hot, wakes a sleeper it hadn't troubled when they dropped off, up to 36 hours owed. Left
  idle, a person drinks or eats what they carry and drifts back to sleep.
- **Shaken** by someone close (`wake <someone>`): up to 48 hours owed.
- **Stupor**: severe conditions dull the mind. Their stages carry a `stupor` effect, hours
  taken off all of the above (severe dehydration and moderate hypothermia 16, wasting 8,
  dying of hunger 20, heat exhaustion 8), so someone who falls asleep that far gone may
  never wake.
- Needs and conditions say nothing while you sleep; on waking you feel what ails you.

## Temperature

There is no climate yet: each room has a static air temperature in degrees Celsius
(`room.temperature`, default 20, set with `@temperature <celsius>`). A burning campfire adds
its `heat` (10 degrees) to the place it burns in. A piece of firewood burns in flames for
half an hour; then the fire dies down to embers (6 degrees, light 20, barely enough to see
by) for twice as long as the flames burnt, up to six hours. Feeding embers brings the
flames back. Players never see numbers: the room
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
- Starving (hunger 70% of the way to death) halves the cold side of the band (nothing to
  burn for shivering); parched (thirst 70% of the way) halves the hot side (nothing to sweat).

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
| hypothermia | < 35 | mild | shivering: +1 tiredness, +100 kcal per hour, agility x0.9 |
| | < 32 | moderate | +2 tiredness, +250 kcal per hour; agility x0.6, strength x0.85, endurance x0.65, perception x0.9 |
| | < 28 | severe | unconscious |
| | <= 24 | fatal | dies |
| hyperthermia | >= 38.5 | heat exhaustion | +2 tiredness, +400 g of water per hour; endurance x0.75, strength x0.9, perception x0.9 |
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
