# Backlog

Working list for the maintainer. Top item is in progress. Remove items when done
(the commit history keeps the record). See `docs/architecture.md` for the design.

## Waiting for the owner's go-ahead
- Logged-out characters stay in the world and an AI keeps them alive (eats, drinks,
  rests, keeps warm, treats wounds) until the player returns. Until then they keep ticking
  unattended.
- LLM generator behind `generator.draft(context)`, generating the next area ahead of the
  traveller (asynchronously) with the template generator as fallback.

## To revisit after playtesting
- Real-time length of journeys: speeds now follow the owner's reference, so a mile of
  mountains or marsh takes about 17 real minutes.
- How often wolves and bears turn up and attack, how fast food spoils and how long
  illnesses and wounds last.
- Whether stopping at every cave or hollow never seen before gets in the way of travel.

## Later
- Carts and other large things that move, seen from afar.
- Wounded game that runs off bleeding and can be tracked.
- Predators going after dogs and horses.
