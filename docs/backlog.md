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

