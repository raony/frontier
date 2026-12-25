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
| thirst | grams of water short | 80/h, +1/kg/h at work, plus sweat (see below) | water, absorbed 800 g/h from a 1.2 L stomach | thirsty 1%, very 3%, desperately 6% of body weight | dehydration: mild 2%, moderate 5%, severe 10%, collapse 13%; dead at 15% |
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

### Food (`world/living/food.py`, `foods.py`, `cooking.py`)

What a food is like goes by its name (`foods.KINDS`): how many days it keeps at 15 C (twice
as short every ten degrees warmer, almost for good in frost), how risky it is raw, and what
cooking makes of it. It goes from good to "going bad" (at 60% of its time) to "rotten".
Eating 300 kcal carries a risk of stomach sickness: raw game 5-15%, mussels 12%, going bad
+12%, rotten +60%.

- `cook` (20 minutes, four pieces at once, over flames or embers): safe, 20% more kcal, keeps
  at least four days. The unskilled burn a fifth of it (`cooking` skill).
- `dry` (six hours, twelve pieces of meat): a third of the weight, keeps 120 days.
- `eat all <food>`: a meal, three minutes a bite, until full.

### Water

A liquid's `taint` is the risk of getting sick from a litre of it. Springs are clean, creeks
and brooks nearly so (0.5%), marsh pools foul (25%, "murky"). `boil` clears it: a quarter of
an hour in a clay pot (`search for clay`, `make pot`), half an hour in a skin with a hot
stone. Left to themselves people leave murky water, raw and bad food alone until very
thirsty or hungry.

### Illness (`world/health/illness.py`)

Catching something starts a course: hours unnoticed, then a rise to its peak and a fall, over
one to five days. The peak is luck times frailty (starved, parched or worn out bodies fare
worse); lying down makes it pass 1.5 times as fast, hunger and thirst slow it down.

- **stomach sickness** (bad food, foul water): thirst up to 220 g/h more, weakness, vomiting
  that empties the stomach. Dangerous mostly for the water it costs.
- **fever** (long chills, above all when wet; infected wounds): weakness, thirst, tiredness,
  and sleep that is hard to wake from.

### Wounds (`world/health/injuries.py`, `accidents.py`, `treatment.py`)

A wound is a record on the creature: kind, body part, severity (0 to 1), bleeding, dirt,
infection, bandaged, splinted. The conditions felt and seen follow from it; what a wound
impairs depends on the part (a leg slows, a hand holds less, the head dulls the senses).

- **Bleeding** clots by itself; a bandage cuts it to a tenth. A deep cut (severity 1) left
  alone knocks out in about two game hours and kills in about four. Blood returns at 3% a day.
- **Infection**: likelier the dirtier the wound, grows with its gravity and brings a fever
  past 0.45; a bad dirty bite kills in three or four days, a scratch clears by itself.
- **Healing** takes days to weeks, 1.5 times as fast lying down, half when starving, not at all
  while infected; an unsplinted bone at 30%.
- **How it happens**: falls while travelling (mountains, darkness, forced pace, exhaustion,
  snow, load), wolves and bears (`world/creatures/predators.py`), a slip of the blade when crafting or butchering, burns while cooking, frostbite
  on bare hands and feet below about -4 C with the wind; frozen through, the part is lost.
- **`treat`** does what it can with what is in reach: bandage (from a shirt), yarrow or moss;
  washing with the cleanest water; a splint of a stick (firewood or a pole) and cord. `chew willow` eases a fever.

## Temperature

The air of a place (`location.air`) follows the season and the weather out in the land
(see `docs/climate.md`) and is static in hand-built rooms (`room.temperature`, default 20,
set with `@temperature <celsius>`). A burning campfire adds
its `heat` (10 degrees) for whoever is right by it. A piece of firewood burns in flames for
half an hour; then the fire dies down to embers (6 degrees, light 20, barely enough to see
by) for twice as long as the flames burnt, up to six hours. Feeding embers brings the
flames back. Players never see numbers: the room
mentions the air unless it is mild ("It is freezing here."), and `status` shows the air
and how the body feels: chilly, comfortable or warm while it copes; cold or hot when it is
losing or gaining heat (freezing or sweltering when it falls far short). `@temperature` shows builders the numbers.

### Body heat

Every creature has a core temperature (37 C, `creature.thermal.core`), kept by a balance of
watts (`world/temperature/thermal.py`) between the heat it makes and the heat it loses:

- **Made**: a basal rate (4.08 W x mass^0.75, 88 W for a person) times its `metabolism` and
  what it does: asleep 0.9, lying 1.0, standing 1.3, working 1.3 + 2.4 x `exertion`. In the
  cold it shivers for up to one basal rate more, paid in kcal (about 75 an hour); not below
  a core of 32 C, and half as well when starving (hunger 70% of the way to death).
- **Lost dry**: (core - air) x skin (0.1 m2 x mass^(2/3)) through three resistances in a
  row: the skin (its vessels open or close, 0.02 to 0.12), fur and clothing (0.155 per clo),
  and the layer of air around them (0.11 in calm air, half that in a
  3 m/s breeze, a third in a strong wind). Clothing is averaged over the skin by each body
  part's `area`; someone too warm loosens it, halving what it keeps in.
- **Lost by sweat**: up to 400 W per m2 of skin, less in damp air (`Weather.humidity`), in air above
  25 C and under clothing (linen lets it out, wool less, hide hardly: `holds_sweat`),
  paid in water (1 g per 0.675 Wh); half as much when parched (thirst 70% of the way).
  Animals sweat or pant through their fur up to `cooling` basal rates.

The body adjusts skin, shivering and sweat to stay at, or go back to, 37 C. What it cannot
balance is stored in it: 3500 J a kilogram moves the core by a degree, so small bodies cool
faster than big ones. Rough figures for a person after four hours:

| | -5 C | 4 C | 18 C | 28 C |
|---|---|---|---|---|
| naked, standing | 32.7 C, hypothermia | 36.0 C, cold | fine | fine |
| shirt, trousers and shoes, asleep | 33.7 C | 36.5 C, cold | shivers a little (19 kcal/h) | fine |
| the same, walking | fine | fine | sweats 0.2 L/h | sweats 0.35 L/h |
| full winter clothes, asleep | shivers (41 kcal/h) | shivers a little | fine | fine |
| the same, climbing mountains with a load | sweats 0.4 L/h | 0.5 L/h | 39.8 C, overheats | 45 C, deadly |

### Getting wet (`world/temperature/wetness.py`)

Every garment has a wetness from 0 to 1, as do bare skin and fur. Rain soaks the outermost
thing on each part of the body first (3 mm/h: a coat in a couple of hours) and goes through
to the next as it fills up; snow wets four times less, sweat soaks what is next to the
skin, and walking into a marsh wets feet and legs. A soaked garment keeps only
`kept_when_wet` of its warmth (0.3; wool 0.65, coats 0.5), and water drying off the skin
costs up to 120 W per m2. Fur sheds 60% of the water. Clothes dry in some five to ten hours
on the body, in an hour or two by a fire (also those lying by it), slowly when laid aside.

### Sleeping out (`world/climate/shelter.py`)

Lying out in the land a quarter of the skin is on the ground, which draws heat like thin
air unless bedding lies under it (each heap 1 clo, up to 3). Sleep pays back 0.8 as much on
bare ground and 0.6 as much in the rain. A lean-to (`build shelter`: four pieces of wood, two
among trees, an hour) lets in 5% of the rain and 30% of the wind and lasts twenty days.

### Stages

| condition | core | stage | effects |
|---|---|---|---|
| hypothermia | < 35 | mild | shivering: +1 tiredness per hour, agility x0.9 |
| | < 32 | moderate | +2 tiredness per hour; agility x0.6, strength x0.85, endurance x0.65, perception x0.9 |
| | < 28 | severe | unconscious |
| | <= 24 | fatal | dies |
| hyperthermia | >= 39.2 | heat exhaustion | +2 tiredness per hour; endurance x0.75, strength x0.9, perception x0.9 |
| | >= 40.3 | heat stroke | unconscious |
| | >= 42.5 | fatal | dies |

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
