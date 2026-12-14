# Backlog

Working list for the maintainer. Top item is in progress. Remove items when done
(the commit history keeps the record). See `docs/architecture.md` for the design.

## Creatures
- `unequip <item> from <animal>` to take saddlebags off a horse.
- Animal behaviour: follow, fetch, being led or ridden.

## Light
- Lanterns that burn oil and can be refilled; campfires as room light sources.

## Clean-ups (next)
- Grammar: "a boots", "a trousers" (plural items, "a pair of"), "nothing left of rest of apple".
- Broken or unregistered commands: `forage`, `@setweight`, `examine`, `light`.
- Dead code and mixed patterns: unify handlers per `docs/architecture.md`.

## Design questions for the owner
- Tiredness balance: a HardExit costs 30 and death is at 100 (four hard moves).
