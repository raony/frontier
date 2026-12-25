# Backlog

Working list for the maintainer. Top item is in progress. Remove items when done
(the commit history keeps the record). See `docs/architecture.md` for the design.

## Waiting for the owner's go-ahead
- Logged-out characters stay in the world and an AI keeps them alive (eats, drinks,
  rests, keeps warm, treats wounds) until the player returns. Until then they keep ticking
  unattended.
- LLM generator behind `generator.draft(context)`, generating the next area ahead of the
  traveller (asynchronously) with the template generator as fallback.

## The coastal village (the owner's design)
Put off by the owner for now. The only civilization on the whole map, on the coast. Players go there to have things repaired
and to get refined goods: steel axes, machetes and so on (`SteelAxe` and `Machete` exist, but
nothing gives them out yet). To decide with the owner:
- Where on the coast it lies, and whether new characters begin in it.
- How things are paid for: barter (hides, dried meat, planks) or coin.
- What the smith does to a worn steel blade: `Tool.soundness` already wears down, and `repair`
  already says that steel takes a smith.
- Who serves there: fixed shopkeepers without AI for now.

## To revisit after playtesting
- Real-time length of journeys: speeds now follow the owner's reference, so a mile of
  mountains or marsh takes about 17 real minutes.
- How often wolves and bears turn up and attack, how fast food spoils and how long
  illnesses and wounds last.
- How long building and woodcutting take, and how fast trees grow back.
- Whether stopping at every cave or hollow never seen before gets in the way of travel.

## Later
- More to build: a door that can be barred, a fence, a drying rack, a raft, a bucket.
- Feathers for arrows; seasoning wood before it makes a good bow.
- Carts and other large things that move, seen from afar.
- Wounded game that runs off bleeding and can be tracked.
- Predators going after dogs and horses.
