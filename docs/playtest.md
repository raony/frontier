# Playtest notes

What changed since the last playtest (December 17, 2026) and how to try each thing in the
game. Newest work is at the bottom. Remove what has been tested.

Handy for testing (as `owner`): `@settime 17:55` moves the clock, `reset alice` makes her
well again, `py import world.actions.action as a; a.TIME_SCALE = 0.05` makes every action
20 times faster (put it back to `1.0` afterwards).

## 1. The sky tells you the time of day
Before, a single sunset message at 18:00 could come late, and nothing told you it was
getting dark. Now, awake and outdoors (also while busy), you are told of first light
(05:30), sunrise (06:00), the sun getting low (17:00), sunset (18:00), dusk (19:00) and
nightfall (19:36, when it gets too dark to see). Those hours are for the start of the year;
see 17, days now get longer and shorter.

- Try as owner: `@setdatetime 1-1-1 17:59:50`, while the other character does something.
- Expect within seconds: "The sun sets beyond the western horizon."
- `@setdatetime 1-1-1 19:35:50` gives "Night falls." and `look` is then too dark.

## 2. Do anything for a while
One shared mechanism now, so every repeatable action takes a time at the end: a length
(`2h`, `90m`, `for 3 hours`) or a moment (`until dusk`, `until dawn`, `until noon`,
`until sunset`, `until dark`, `until midnight`).

- `forage until dusk`, `search for firewood 2h` (fills your hands, then piles the wood at
  your feet), `search for water 4h` (stops as soon as it finds some).
- `rest 2h`: "You mean to rest for about 2 hours (20 min real time).", then you get up by
  yourself. `rest` again while lying down, with a time, sets the time.
- `sleep until dawn` or `sleep 6h`: you are up when the time comes (within ten game
  minutes), or awake earlier if you have slept enough.

## 3. Waking is harder
- Ordinary tired (drowsy): `sleep`, then `wake` works. Worn out ("sleepy" or worse, 24 hours
  of sleep owed or more): "You are too tired to wake." until you have slept some of it off.
- Thirst, hunger, cold or heat that sets in while you sleep wakes you ("You wake up." "Your
  mouth is parched."). Leave the character alone for five real minutes and they drink or eat
  what they carry and "drift back to sleep".
- Severe dehydration, hypothermia or starvation do the opposite: "You try to wake, but your
  mind won't clear." Falling asleep that far gone can kill.
- `wake <someone>` shakes a sleeper next to you awake.
- Asleep you no longer get messages about your needs; on waking you feel what ails you.
- Try as owner: `py self.search("alice").sleep.value = 40`, then alice `sleep` and `wake`.

## 4. You remember where you left things in an area
- Drop some firewood, `step away` (or find water, approach someone...) and `look`: the pile
  stays listed, "In the distance: firewood (4)", and `approach firewood` takes you back.
  Before, it dropped out of sight. Only you see it, and leaving the area forgets it.

## 5. Long tasks look after themselves
- **Water.** On a timed task (`forage 6h`, `search for firewood until dusk`), thirsty and
  with empty skins, the character goes to the nearest water they know ("You set off to
  fetch water."), drinks, fills every skin, comes back to the pile they left and goes on.
  They know water they found, marked or walked past by day, up to three hours away.
  Standing by water they drink and refill on their own. `stop` calls off the trip and the
  task.
- **Sleep.** Drowsy at night (or sleepy at any hour) they stop, sleep and go on after waking.
  This holds for journeys too.
- Try: find water, fill nothing, go one area over, `forage 6h`, and as owner
  `py self.search("alice").thirst.value = 1500`; within 100 real seconds they set off.

## 6. The moon
- A month is one moon: new on the 1st, full on the 16th (`date` tells the day, `time` tells
  the moon at night: "A half moon is up."). Around full moon (11th to 21st) open land can be
  seen by moonlight; the forest stays dark. You are told when moonlight comes and goes.
- `look north` at night needs moonlight now; a torch only shows what is close by.
- Try as owner: `@setdatetime 1-3-16 22:00`, then `look` and `look north` on the plains.

## 7. Effort counts
- Hunger, thirst and body heat follow what you do: foraging and searching burn about 40%
  less than walking, hills and mountains far more than plains, and a heavy load up to
  double. Tiredness per hour now grows with the terrain too, so a day in the mountains
  wears you out about twice as fast as one on the plains.

## 8. Building a fire takes ten game minutes
- `build fire` starts it (100 real seconds, `stop` gives up); the fire burns at the end.

## 9. Whisper and shout
- `whisper <message>` reaches only those right by you, `whisper bob = <message>` only bob.
- `shout <message>` reaches the whole area and the six around it ("Someone shouts from the
  south, ..."), and wakes sleepers who aren't too far gone. `say` still fills the area.

## 10. Animals look after themselves
- Dogs and horses drink and feed off the land, and doze by themselves, so they no longer
  die of thirst. In a dry or bare place, or indoors, they need water left near them, and a
  dog eats food lying by it.

## 11. Body heat in watts
- Hard work or heat makes you sweat, which costs water (a day's walk in mild air: about
  two litres on top of the usual); the cold makes you shiver, which costs food. You only
  cool down or overheat when neither is enough.
- Sleeping out in light clothes near freezing is dangerous now; a coat or a fire solves it.
  Climbing loaded in full winter clothes in warm weather overheats you.
- `status` says how you feel; as owner, `@temperature -5` sets the air of a place and shows
  the numbers.

## 12. Skills grow with practice
- Foraging, searching, hunting, crafting and reading the time (`time`) improve by doing them:
  about 40 game hours to novice, then ever more slowly. You are told when you reach a new
  level; `skills` lists them. Searching for things also sharpens perception, very slowly.

## 13. Hunting
- `search for stones`, then `make knife` (a stone), then `make spear` (a pole and
  the knife). `make` alone lists what can be made.
- With a spear or a stone in hand, `hunt` looks for game, stalks it and strikes. `hunt 4h` or
  `hunt until dusk` keeps at it, packing small game and stopping at the first deer.
  `hunt deer` goes after one you see; `stalk deer` only creeps up to it.
- `butcher dead hare` gives raw meat (a deer feeds you for two weeks) and a hide. See 21 for cooking it.
- Untrained you will mostly fail; a stone is good only for hares. Hunting the same region
  over and over thins out its game for weeks.

## 14. Snares
- `search for fibres`, `make fibres`, `make cord`, `make snare`, then `set snare` out in the land. Come back
  hours later, go up to it and `check snares`. Pick a snare up to take it down. One snare
  catches a hare every few days, more with the hunting skill; set several.

## 15. Remembering the land
- You remember where you left things when you come back to an area, not only while you stay.
- Memories fade: a way walked once lasts about ten game days for someone untrained
  (40 real hours), much longer if you walk it again, and with the new `wilderness` skill,
  which grows by walking. Marks and water last three times as long.

## 16. Small things
- Violent shivering numbs your fingers: you can hold only half as much.
- Travelling due east or west no longer takes 15% longer than it should.
- `pace slow`, `pace steady` or `pace forced` sets how hard you press on when walking: slow
  is easier and notices more, forced is a third quicker and nearly twice as tiring.

## 17. Seasons
- The year starts with spring: months 1-3 spring, 4-6 summer, 7-9 autumn, 10-12 winter (a
  season is 15 real days). `date` names it: "late spring".
- Summer days run from about 4:00 to 20:00, winter days from 8:00 to 16:00.
- Foraging: best in autumn (nuts, berries, mushrooms), eggs and greens in spring, very
  little in winter. The air is warm in summer and below freezing on winter nights.
- Try as owner: `@setdatetime 1-11-15 12:00`, then `look`, `status`, `forage 4h`.

## 18. Weather
- `look` and the new `weather` command tell the sky, rain, snow, wind and snow on the ground;
  outdoors you are told when it changes ("It starts to rain.").
- Wind and cold bite: in light clothes a clear spring night is chilly, a storm freezing.
- Steady rain stops you building a fire in the open; a downpour puts it out.
- Only whoever is right by a campfire is warmed by it now, not the whole square mile.
- Try as owner: `@weather storm` (also clear, cloudy, drizzle, rain, windy), then `@weather
  free`. `@temperature free` gives an area back to the climate after `@temperature -5`.

## 19. Getting wet
- Rain soaks your clothes from the outside in, sweat from the inside out, and walking into a
  marsh wets your legs. Wet clothes warm far less; `status`, `inventory` and `look` show "damp",
  "wet", "soaking wet". They dry in hours on you, in an hour or two by a fire (also laid by it).
- Try as owner: `@weather storm`, wait three or four real minutes outdoors, `status`; then
  `@weather clear` and sit by a fire.

## 20. Camping
- `build shelter`: a lean-to from four pieces of wood (two in the forest), an hour of game time.
  It keeps the rain and most of the wind off you and off a fire built by it.
- `search for bedding` gives a heap of dry grass; drop it by you and sleep on it: warmer and
  better sleep than on the bare ground ("The bare ground is hard and cold.").

## 21. Cooking, and food that goes bad
- Raw meat spoils in a day or two, berries in five, nuts keep; you see "(going bad)" and
  "(rotten)". Raw, bad or rotten food can make you sick hours later.
- By a burning fire: `cook venison` roasts every piece you have there, four at a time.
  `dry venison` (six game hours) makes it light and lasting. Keep firewood by you and you feed
  the fire yourself. Unskilled cooks burn some.
- `eat venison` is a bite, `eat all venison` a meal until you are full.

## 22. Water you should boil
- Water from a marsh pool is "murky" and makes you sick about one time in four a litre;
  springs are clean and creeks nearly so.
- `boil waterskin` by a fire, with a stone by you (`search for stones`); or `search for clay`,
  `make pot`, `fill pot = pool`, `boil pot`.

## 23. Getting ill
- Stomach sickness from food or water, a fever from staying cold and wet. They come on slowly,
  peak and pass in days; rest, eat and drink to get over them sooner.
- Try as owner: `py self.search("alice").illness.catch("stomach sickness", 0.7)`; it sets in after
  some hours (up to two or three real hours), `reset alice` clears it.

## 24. Wounds
- You can fall on a journey (above all in mountains, in the dark or at a forced pace), cut
  yourself making a knife or butchering, burn a hand cooking, and freeze bare hands and feet.
  `status` tells where it hurts; others see it when they look at you.
- `treat` tends your worst wound, `treat left leg` a given one, `treat bob` someone else's.
  Bandages: `make bandage` from a shirt you don't wear. Herbs: `search for herbs`, then `treat` uses
  them. Wash wounds with clean water; a broken bone needs firewood and cord for a splint.
- A deep cut kills within hours if nothing is done; a dirty one can fester for days and
  bring a fever (`chew willow` helps).
- Try as owner: `py self.search("alice").injuries.hurt("cut", 0.8, "left arm")` (kinds: cut, bite,
  bruise, sprain, fracture, burn, frostbite).

## 25. Wolves and bears
- Out in the land something may catch your scent, more at night and with raw meat or blood
  about. Wolves come in packs, bears alone (not in winter). They watch, come closer, then attack.
- What helps: a burning fire by you (they hardly dare), a dog (it warns you and wakes you),
  company, a spear in hand, `scare` before they attack, raw meat dropped and left behind.
- `fight` trades blows (you fight back by yourself when attacked), `flee` runs for the nearest way
  out. Wolves mostly leave you with bites to treat; a bear can kill.
- Try as owner, with a character out in the land:
  `py import world.creatures.predators as p; c = self.search("alice", global_search=True); p.bring(c.location, "wolf", c)`

## 26. Better tools, leather and clothes
- `make` lists it all. Spears: fire-hardened (over a fire) and stone-tipped. A `bow` with `arrow`s, or
  a `sling` with stones, strikes game from afar.
- `throw spear at deer`: at an animal you see; twice as sure from close by.
- `tan deer hide` (blade and fire), then `make mittens`, `hood`, `boots`, `trousers`, `coat`. They
  keep frost off your hands and feet.
- `make axe`, then `chop wood` (or `chop wood 3h`) where trees grow: six pieces of firewood a tree.
  Handles, spears, bows and arrows need poles now: see 31.

## 27. Hiding, and animals that run far
- `hide` (best in the forest): others lose sight of you until they notice you. Moving, talking or
  working gives you away. `hide stop` comes out.
- A deer that runs may cross into the next area: "The deer runs off to the north." Follow it within
  two game hours and you may find it there.
- A limping dog or horse now slows down whoever walks with it, and wandering animals take as
  long as you to cross a mile. You can't throw a stick a mile any more.

## 28. A bigger world, seen better or worse
- The map has 91 regions now (19 before). As owner: `@region` draws it, `@region 3,-1` tells what
  one is, `@region 3,-1 = hills, a crooked oak` changes it.
- Walking is slower off the plains, as you asked: 2.5 mph on plains, 1.25 in forest and hills,
  0.6 in mountains and marsh. `north` tells you how long a mile takes.
- Without the `wilderness` skill you may walk past what marks a region (the lone oak) without
  noticing; searching finds it.
- `travel <direction>` stops when you come upon a cave or hollow you never saw. `travel on` goes on.
- Caves can have a passage and a chamber further in.
- `look north` shows smoke or a glow if a campfire burns a mile that way.
- New characters start at the lone oak.

## 29. Small body things
- With the `healing` skill, `status` tells you early: "Thirst: quenched, though your lips are a
  little dry".
- Damp air makes it harder to cool down; hide clothes hold sweat in more than linen. Hard work no
  longer counts as overheating as early as before.

## 30. Bows shoot at wolves too
- Out of arrows, `hunt` now says so: "You have no arrows for your bow."
- `shoot deer`: at an animal you see, from where you stand, after ten real seconds of aiming.
- `fight` with a bow in hand and arrows shoots at wolves and bears while they keep their distance.
  Once they are on you a bow is no better than a stick; hold a spear.

## 31. Trees, timber and fibres
- `look` names the trees that grow in an area; `trees` tells what each is good for. Each area has two
  to four kinds, the same for everyone. Yew is rare and makes the best bows; ash the best spears;
  oak buildings last longest; hazel and willow grow on the plains, as brush.
- Get it: `cut poles` (knife, axe or machete), `fell tree` or `fell oak` (axe) for three logs,
  `chop wood` for firewood, `strip bark` off linden, elm or willow. All take a time: `cut poles 2h`.
- Work it: `split log`, `split log into planks` (oak, ash, pine), `make fibres` out of bark strips,
  nettles or reeds (`search for fibres`), `make cord` out of fibres.
- Use it: `make spear`, `make bow`, `make arrow` (six now), `make axe`. The best wood by you goes into
  a spear or a bow, or name it: `make yew bow`.
- An area can be cut bare; saplings take months to grow back, trees two years.
- Steel axe and machete can't be made or found yet; they will come from the village. To try them, as
  owner: `py from evennia import create_object as c; c("typeclasses.tools.SteelAxe", key="steel axe", location=self.search("alice", global_search=True))`
  (or `Machete` and `machete`).

## 32. Building
- `build` lists it all: lean-to, hut, log cabin, bed, wooden chest. Lay the materials by you, then
  `build hut` or `build cabin 4h`.
- It goes up in stages and the work stays where you left it: stop, `look half-built hut` to see what
  it needs next, and `build hut` again. Others can go on with it.
- `hut` takes you in, `out` brings you out. Inside there is no rain or wind, it is milder than
  outside, and a fire warms it more. A `bed` beats the bare floor.
- Everything ages: a lean-to weeks, a hut a year or more, a cabin many years. `repair hut` with three
  poles makes it as good as new.

## 33. Several of a thing in your hands
- Firewood, poles, planks, stones, arrows, fibres, cord, clay, grass and food go in one stack:
  `get all firewood`, `get 4 poles`, or `get pole` again and again. Before, each took a hand.
- The limit is weight and bulk: about 6 pieces of firewood or 3 poles in one hand, 13 or 7 in both.
  Different things, or poles of different trees, need a hand each.
- `drop poles` puts the whole stack down, `drop 2 poles` some. `put 3 stones in backpack` and
  `give 2 poles to bob` work the same way. Put down or packed away, a stack comes apart.
- `make`, `build`, `eat`, `throw` and fires take what they need out of the stack.
- What you search for joins the stack in your hands too, so an armful of firewood takes fewer trips.

## 34. A bundle on your back
- With a cord or a bundle of fibres by you: `tie poles`, `tie 8 firewood`, `tie log`. It takes three
  game minutes, and uses what lies by you as well as what you hold.
- `wear bundle`: on the back it weighs on you half as much as in the hands, which stay free. It goes
  over a backpack; `wear bundle on horse` works too. One bundle holds up to 36 kg.
- `remove bundle` or `drop bundle` sets it down; `untie bundle` gives it all back, the cord too.
- Crafting and fires can use what is in a bundle without untying it.

## 35. Tools wear out
- Edges dull with work: a stone knife after a few hours, steel after days. A dull tool shows as
  "(dull)", works at less than half the speed and strikes weaker.
- `sharpen axe` with a stone by you (`search for stones`), a quarter of an hour; a wooden spear is
  whittled with a knife. The better your crafting, the better the edge.
- With a stone by you, you sharpen a dull tool yourself before going on, so a long
  `fell tree 6h` doesn't grind to a halt.
- Tools also break: "(falling apart)", then "(broken)". `repair axe` with a pole and a cord; a bow, a
  sling or a stone-tipped spear with a cord. A stone knife or a plain spear is made anew.
- Steel lasts far longer. A new handle for a steel axe you can fit yourself; a worn machete takes a
  smith, and there is none yet.
- To see it without the wait, as owner: `py self.search("stone axe").edge = 0.1` with the axe by you.
