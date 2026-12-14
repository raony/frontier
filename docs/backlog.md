# Backlog

Working list for the maintainer. Top item is in progress. Remove items when done
(the commit history keeps the record). See `docs/architecture.md` for the design.

## Encumbrance (next)
- Bulky items (large volume) need both hands even when light.
- Encumbrance: carried weight adds tiredness. Weight held in hands tires more than the same
  weight worn or inside worn containers.

## Body and capabilities
- Locomotion gated by `walk` parts: missing legs means crawling (slower, more tiring) or no
  movement at all.
- Actions gated by capabilities: eat needs `eat`, look needs `see`, hearing room sounds
  needs `hear`.
- Creature types: dog and horse typeclasses on the quadruped plan (mouth grasps, saddlebags on
  the back), with configurable needs (hunger, thirst, tiredness rates).

## Light
- Light sources (torch, lantern) with fuel that burns over time; `light` / `extinguish`.
- Room light = ambient (sun outdoors, none indoors) + lit sources in the room or carried
  by its occupants; vision uses the aggregate.

## Clean-ups
- Grammar: "a boots", "a trousers" (plural items, "a pair of"), "nothing left of rest of apple".
- Broken or unregistered commands: `forage`, `@setweight`, `examine`, `light`.
- Dead code and mixed patterns: unify handlers per `docs/architecture.md`.

## Design questions for the owner
- Tiredness balance: a HardExit costs 30 and death is at 100 (four hard moves).
