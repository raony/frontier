from evennia import CmdSet

from .carry import CmdDrop, CmdGet, CmdGive, CmdPut
from .equip import CmdEquip, CmdUnequip
from .hold import CmdHold
from .inventory import CmdInventory


class EquipmentCmdSet(CmdSet):
    key = "Equipment"

    def at_cmdset_creation(self):
        self.add(CmdGet())
        self.add(CmdDrop())
        self.add(CmdPut())
        self.add(CmdGive())
        self.add(CmdInventory())
        self.add(CmdHold())
        self.add(CmdEquip())
        self.add(CmdUnequip())


__all__ = ["CmdDrop", "CmdEquip", "CmdGet", "CmdGive", "CmdHold", "CmdInventory", "CmdPut", "CmdUnequip", "EquipmentCmdSet"]
