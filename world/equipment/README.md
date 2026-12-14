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
- Commands (`commands/`): `hold[/left|right|main|off|both]`, `equip`/`wear`,
  `unequip`/`remove`, in `EquipmentCmdSet`.
