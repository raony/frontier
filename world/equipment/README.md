# Equipment Package

This package contains equipment-related systems for the Frontier MUD game.

## Contents

### holding.py
The holding system allows characters to hold items in their hands. It includes:

- **HoldableMixin**: Mixin for items that can be held
- **HoldableItem**: Base typeclass for holdable items
- **HeldItemsHandler**: Handler for managing held items
- **HolderMixin**: Mixin for entities that can hold objects

### equipment.py
The equipment system for wearable items. It includes:

- **EquippableMixin**: Mixin for items that can be equipped
- **EquipmentHandler**: Handler for managing equipped items
- **WearerMixin**: Mixin for entities that can wear items
- **Equipment type classes**: Specific classes for different equipment slots

### exceptions.py
Centralized exception classes for the equipment system:

- **NotInInventoryError**: Raised when an item is not in inventory
- **NotEquippableError**: Raised when an item cannot be equipped
- **AlreadyEquippedError**: Raised when an item is already equipped

### Key Features

- Tag-based holding system using Evennia's tag system
- Support for main hand and off hand slots
- Weight-based holding restrictions
- Automatic cleanup when items leave inventory
- Display name integration showing holding status
- Weight indicator on holdable items only, relative to the looker's `holding_strength`:
  `░` (fits one hand), `▒` (fits all hands), `█` (too heavy). Hidden when
  `command_narration=True` and for lookers without `holding_strength`.

## Usage

```python
from world.equipment import HolderMixin, HoldableMixin

# For characters that can hold items
class Character(HolderMixin, ...):
    pass

# For items that can be held
class Weapon(HoldableMixin, ...):
    pass
```

## Related Files

- `world/equipment/equipment.py` - Equipment system for wearable items
- `world/equipment/commands/hold.py` - Commands for holding/using items
- `world/equipment/commands/equip.py` - Commands for equipping wearable items
- `world/equipment/tests/` - Holding system tests
