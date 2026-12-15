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
- Walking a single step into unexplored land without `travel`.

## Travel pace and effort
- Speeds closer to the owner's reference (D&D-like, 20 miles a day on plains): plains
  ~2.5 mph, forest and hills ~1.25 mph, mountains and marsh ~0.6 mph.
- Tiredness per hour of effort by terrain instead of per mile, so a day in the mountains
  wears a traveller out more than a day on the plains. There is no hard-coded travel day:
  the tiredness and speed models decide how far someone gets; the player chooses to push
  on or rest.
- Compensate the ~15% longer east/west zigzag in leg time.
- Paces later: slow (less tiring, notices more) and forced (faster, much more tiring).
- Real-time length of journeys stays as is for now (semi-idle play: set off, log out,
  come back); to be revisited.

## Timed actions
- Move other slow work onto `world.actions`: building a fire, crafting, cooking, eating a
  big meal, sleeping; give each its own duration.
- What busy creatures may still do (look, talk) versus what interrupts them.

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

