# Backlog

Working list for the maintainer. Top item is in progress. Remove items when done
(the commit history keeps the record). See `docs/architecture.md` for the design.

## Geography follow-ups
- LLM generator behind `generator.draft(context)`, generating the next area ahead of the
  traveller (asynchronously) with the template generator as fallback.
- Discoveries and events on the way that interrupt travel (a cave mouth, tracks, weather).
- Nested local places beyond one level; rooms inside caves.
- Bigger world map and a way for builders to draw it; place the old Meadow/Creek rooms
  and new players' start on it.
- Before setting off, say how long a step will take ("about 40 minutes"); let `look`
  name where each way leads (north: back up to Rocky Slope).
- Night light from the moon: its phase (and cloud cover) sets how much can be seen out
  in the open at night. A torch or campfire lights only what is close by; it should not
  let you `look` over a neighbouring area, so looking afar at night depends on the moon.

## Proximity follow-ups
- Stealth (part of hunting): actively keeping hidden lowers `concealment`, so wild
  animals don't notice you and you can approach them; slower movement while sneaking.
- Hunting: a `Seek` for game in the area (tracks, wariness, the hunting skill).
- Players hiding from each other with the same sighting mechanism (people are always
  seen for now).
- Game depletion: hunting lowers a region's game, which recovers over time.
- Predators, fed by the game of the regions around them.
- Seasons: forage (and what it yields) changing through the year.
- Water quality: stagnant water (marsh pools) that makes you sick unless boiled.
- Cutting trees for wood (needs an axe), beyond deadwood.
- Skills as numbers inside (like abilities), still shown to players only as bands.
- Practice: using foraging, hunting and the like slowly raises perception.
- Tame animals (dogs, horses) don't eat or drink on their own yet, so they eventually
  die of thirst; they need to graze and drink.
- Fleeing animals could run into a neighbouring area.
- Large things that are not fixtures (carts) and how far off things can be seen.
- `say` reaches the whole area; whisper to your spot, shout to neighbouring areas.

## Travel pace and effort
- Speeds closer to the owner's reference (D&D-like, 20 miles a day on plains): plains
  ~2.5 mph, forest and hills ~1.25 mph, mountains and marsh ~0.6 mph.
- Tiredness per hour of effort by terrain instead of per mile, so a day in the mountains
  wears a traveller out more than a day on the plains. There is no hard-coded travel day:
  the tiredness and speed models decide how far someone gets; the player chooses to push
  on or rest.
- Compensate the ~15% longer east/west zigzag in leg time.
- Wandering animals and followers still cross timed exits at once.
- Paces later: slow (less tiring, notices more) and forced (faster, much more tiring).
- Real-time length of journeys stays as is for now (semi-idle play: set off, log out,
  come back); to be revisited.

## Wilderness memory (abilities and skills)
- Remembering where you left your things: what you drop or pile up stays marked for you
  while you are in the area ("In the distance: firewood (4)"), so you can `approach`
  it again; lost only when you leave the area or someone takes it. Today a pile drops
  out of sight as soon as you step away from it (found water, wandered off).
- All of this depends on the person: a `wilderness` skill (with perception and other
  abilities) decides how well they remember where they put things, the ways they have
  walked (`travel to`) and landmarks. Someone poor at it doesn't even notice a region's
  key feature, so can't use it to find the way back later.

## Fire
- Embers: a campfire left unfed dies down to embers that burn several times longer on
  the same wood, with less light and heat, so a night by the fire needs far less wood
  (today a piece burns 30 game minutes either way, about 20 pieces a night).

## Carrying
- Bug: with several things of the same name, `put firewood in backpack` can pick the
  piece on the ground instead of the one in your hand, and then fails when your hands
  are full. Item lookup for carrying commands should prefer what is in hand, then what
  is on you, then the ground; from the ground it is a `get` first, then the `put`, so
  every way of storing works the same.
- `store <item>`: picks it up if it lies by you, or takes it off/out of hand if it is on
  you, then puts it in your main container (the backpack) in one go. Today `store` is
  only an alias of `put`, which needs the item already in reach of your hands.
- `all` in item names: `put all firewood in backpack`, `get all firewood`, `drop all
  stick`... take every matching thing in reach (on the ground by you, in hand, in your
  containers) and handle them one at a time, stopping with a message at the first that
  doesn't fit or can't be held.
- `get <item>` takes it into your hand from wherever it is within reach: the ground by
  you or any container you carry (backpack, belt pouch), without naming the container.

## Timed actions
- Move other slow work onto `world.actions`: building a fire, crafting, cooking, eating a
  big meal, sleeping; give each its own duration.
- What busy creatures may still do (look, talk) versus what interrupts them.

## Conditions drive abilities (the base for the needs below)
Hunger, thirst and tiredness become conditions on the health framework, like hypothermia,
and conditions weaken abilities, which already drive how well actions go.
- A condition stage can carry `{"abilities": {"endurance": 0.8, "perception": 0.9}}`.
  Abilities get a base (what the person is; training raises it later) and a current
  value: base times the effects of every condition on them. Everything reads the current
  value, so carrying, holding, the effort of moving, sighting game and finding food,
  wood and water all react with no special rules.
- Hypothermia and hyperthermia move onto it: numb fingers as lower agility and grip
  instead of a bare movement_factor.
- Dehydration and starvation are conditions driven by the body's deficit (litres of
  water, kcal of reserves), as hypothermia is by core temperature; their last stage
  kills, replacing "a need at 100 kills". The feeling (thirsty, hungry) is separate and
  eases at once when you drink or eat.
- Tiredness in two layers (breath and sleep) also as conditions.
- Small penalties at mild stages (5-10%) and a floor, so it doesn't spiral to death.
- Players see words, not numbers: `abilities` shows the current band with a hint
  ("strength: average (weakened)"); `status` lists the conditions as feelings.
- Order: ability effects from conditions (temperature first), then dehydration, then
  starvation with kcal, then the two layers of tiredness.

## Food and water realism
Today hunger grows 0.3 points a game hour and thirst 1.4, whatever you do: hungry only
~23 h after eating, death after ~14 days; and a forest find (5 x (1 + skill + quality))
is worth 20 hunger points, ~67 hours. A morning of hard work costs no more than a morning
sitting still.
- Energy in kcal: ~2000 kcal a day at rest, ~3500-4500 on a day of walking or gathering,
  from the effort of each action (walking, searching, carrying, the burden).
- Two layers of hunger: the stomach (feeling hungry again a few hours after a meal) and
  reserves (an accumulated deficit: weakness after a day or two, death after weeks).
- Real kcal for food: a handful of mushrooms, berries or onions is little (20-50 kcal);
  nuts and hazelnuts much more (~200 kcal); meat and fat the most. Foraging becomes real
  work and hunting pays.
- Water by effort and heat: ~2.5 L a day at rest, +0.5-1 L an hour of hard work, more in
  the heat (ties into sweating in "Body heat realism").

## Thirst and dehydration
Today thirst is a single number: each 50 g of water drunk takes off a point, so a
person 3 L short stays "parched" after a full 1 L skin. In real life the feeling and the
body's water are two things:
- Thirst (the feeling): eases as soon as you drink, after half a litre to a litre, well
  before the body has made up the loss; and it lags behind, felt only past ~1-2% of body
  weight lost.
- Dehydration (the body's water deficit, in litres): the gut takes in ~0.8-1 L an hour,
  so a big loss is made up over hours, a little at a time; drinking more at once only
  sloshes in the stomach.
- Effects by deficit as a share of body weight: ~2% weaker and slower, ~5% headache,
  heavy fatigue, slow walking, ~10% confused, collapsing, ~15-20% death. The skills to
  notice it (dark urine, headache) before it bites.
- Losses: ~1.5-2.5 L a day at rest, much more walking, working and in the heat.
- So: drink little and often, carry enough, camp by water.

## Two layers of tiredness: breath and sleep
Today there is one tiredness, and `rest` takes it away at the same pace whatever the hour:
eight hours lying down at noon are worth a night's sleep. And the label stays "tired" from
7 to 30, so resting shows no progress.
- Breath (the strain of effort): builds fast with walking uphill, carrying, hard work;
  goes away with a short pause (sitting half an hour after a climb).
- Sleep (the day's weariness): builds slowly all the time you are awake; only sleeping
  clears it. Sleep is deep at night and shallow by day (you wake early, rest less).
- Days get a natural rhythm: short pauses by day, and at night you must stop, make a fire
  and sleep, which ties into the cold of the night and the campfire.
- More bands for each, so a player sees rest working.

## Body heat realism
- Rework the thermal model as a heat balance in watts instead of degrees beyond a band:
  - production: basal rate x activity (rest 1, standing ~1.3, walking 3-4) x metabolism,
    plus shivering (up to ~3x basal, burning calories and tiring);
  - dry loss through clothing resistance (clo);
  - evaporative loss by sweating, capped by how well the clothing lets vapour through
    (fur and wool far less than linen) and by air humidity;
  - stored heat over body heat capacity (~3.5 kJ/kg/K x mass) moves the core.
  Today an overdressed person sitting still overheats too fast (real: sweats, stays near
  37 C) and one walking overheats too slowly (real: exertional heat illness within the
  hour).
- Sweating costs water (thirst rises) and soaks clothing (ties into wetness).
- Hyperthermia thresholds: a core of 38.5-39 C is normal during exercise. Heat
  exhaustion comes from water and salt loss plus strain; heat stroke above ~40 C with
  confusion.

## Ideas waiting for the owner's go-ahead
- Logged-out characters stay in the world and an AI keeps them alive (eats, drinks,
  rests, keeps warm) until the player returns. Until then they keep ticking unattended.
- Wetness: rain, wading and sweat soak clothing and skin, cutting their insulation;
  drying by a fire.
- Climate: outdoor air from the hex biome, the season and the time of day instead of a
  static room temperature; shelter and indoor spaces.
- Frostbite on exposed extremities (per-part condition) and burns from fire.
- Cooking on a campfire.
- More health conditions on the same framework: wounds, bleeding, fractures, illness,
  each with its own treatment.

