from evennia import CmdSet

from .equip import CmdEquip, CmdUnequip
from .hold import CmdHold


class EquipmentCmdSet(CmdSet):
    key = "Equipment"

    def at_cmdset_creation(self):
        self.add(CmdHold())
        self.add(CmdEquip())
        self.add(CmdUnequip())


__all__ = ["CmdEquip", "CmdHold", "CmdUnequip", "EquipmentCmdSet"]
