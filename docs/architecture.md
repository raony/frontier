# Architecture

Frontier simulates creatures (people, dogs, horses, ...) whose bodies decide what they
can do. Systems are small, composable pieces built on three rules:

1. **The body is the source of capabilities.** Holding, wearing, walking, seeing,
   eating are not hard-coded on a character class; they come from body parts.
   Losing a hand removes a holding slot; losing legs changes how you move.
2. **One pattern per system:** a *handler* owns the state, a *mixin* installs the
   handler on a typeclass, a *cmdset* exposes the commands.
3. **Data over subclasses:** body plans, needs and item properties are data
   (dicts, Attributes, Tags) so new creatures and items need no new code paths.

## Pattern

```python
class SomethingHandler:                 # world/<system>/handler.py
    def __init__(self, obj):
        self.obj = obj                  # no cached state: read/write Attributes
                                        # (Evennia caches them already)

class SomethingMixin:                   # installed on typeclasses
    @lazy_property
    def something(self) -> SomethingHandler:
        return SomethingHandler(self)
```

- Persistent values: Attributes with a per-system `category`.
- Boolean/categorical state that must be searchable: Tags with a per-system category.
- Systems react to each other through hooks on the owner (e.g. `at_body_part_lost`),
  never by reaching into another system's storage.
- Display-name decorations (held slot, worn slot, fill state, weight) are contributed
  through `get_extra_display_name_info`-style hooks, not by stacking overrides.
- Command narration (`command_narration=True`) hides state suffixes; the weight
  indicator stays (players gauge weight when picking things up).

## Systems

| Package | Responsibility |
| --- | --- |
| `world/body` | Body plans, parts, capabilities, injuries (losing parts) |
| `world/equipment` | Holding with grasping parts, wearing on part wear slots |
| `world/living` | Being alive, needs (hunger/thirst/fatigue), resting, death |
| `world/perception` | Vision/hearing, light levels, multi-sense messages |
| `world/light` | Light sources (torches), fuel, room light aggregation |
| `world/physical` | Weight, containers, liquids |
| `world/creatures` | Creature typeclasses composed from the above |
| `world/gameclock.py` | In-game time (see `docs/game-time.md`) |

### Body

- `BodyPart`: key, name, `attached_to` (hand -> arm), capabilities
  (`grasp`, `walk`, `see`, `hear`, `eat`), wear slots, `vital`.
- `BodyPlan`: named set of parts (`humanoid`, `quadruped`, `equine`), registered in
  `world/body/plans.py`. A creature stores its plan key and its missing parts.
- `creature.body.can("grasp")`, `creature.body.parts_with("walk")`,
  `creature.body.wear_slots`, `creature.body.lose(part)` (also loses attached parts and
  calls `at_body_part_lost` so held/worn items fall).

### Items

Item roles are mixins + tags: holdable (`hands_required`), wearable (wear slot),
container, liquid container, food, light source. An item never knows who carries it;
holder state is kept on the item as tags pointing at the holder's part keys.

## Roadmap

1. Body foundation; holding and wearing derived from the body; losing parts.
2. Locomotion and actions gated by capabilities (walk, see, eat, grasp).
3. Light sources (torches with fuel) and room light aggregation.
4. Creature types (dog, horse); needs configurable per creature.
5. Clean-ups: inventory display, eating narration, unregistered or broken commands
   (`forage`, `weight`, `examine`), dead code.
