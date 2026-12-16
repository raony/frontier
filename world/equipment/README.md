# Equipment

Holding and wearing, both derived from the creature's body (`world/body`).

- `holding.py`: `HolderMixin` / `HeldItemsHandler`. Holding slots are the body parts
  with the `grasp` capability (hands, a dog's mouth), dominant one first
  (`dominant_grasp`). `holding_strength` is the weight one part can hold; heavier
  items need several parts. Items held by a lost part fall to the ground.
- `equipment.py`: `WearerMixin` / `EquipmentHandler`. Wearables declare a
  `wear_location` (head, feet, ...); the body plan maps it to the wear slots it covers
  (feet -> left foot + right foot). Worn items on a lost part come off.
- State lives on the item as tags: `held`/`holding_slot`, `equipped`/`equipment_slot`.
- Hands first: there is no loose inventory. `get` takes an item into free grasping
  parts (heavy items need several); anything else a creature receives (`give`,
  builders) is grabbed the same way or falls to the ground (`HolderMixin.at_object_receive`).
  Commands that place the item themselves move it with `move_type="hold"` or `"wear"`.
- Containers carry the rest: `put <item> in <container>` (alias `store`, no container =
  first carried container with room), `get <item> from <container>`. Wearable containers:
  `Backpack` (back), `BeltPouch` (waist), `Trousers` (legs, pockets).
- A `Belt` (waist) only takes things made to hang from it (tag `attachable`, category
  equipment: a `Waterskin`): `attach <item> [to <belt>]` (alias `hang`), `detach <item>`
  into a free hand. Things on it stay at hand: `drink waterskin` works without detaching.
- `drop`, `give`, `throw` and `light` work on anything carried: they take the item out of
  its container first (`CarryCommand.ready_in_hand`), which needs a free hand. Worn items
  must be taken off first; `unequip` needs a free hand.
- Commands (`commands/`): `get`, `drop`, `put`, `inventory`, `hold[/left|right|main|off|both]`,
  `equip`/`wear`, `unequip`/`remove`, in `EquipmentCmdSet`.
