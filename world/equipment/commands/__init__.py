from evennia import CmdSet

from .carry import CmdAttach, CmdDetach, CmdDrop, CmdGet, CmdGive, CmdPut, CmdStore, CmdThrow, CmdTie, CmdUntie
from .equip import CmdEquip, CmdUnequip
from .hold import CmdHold
from .inventory import CmdInventory


class EquipmentCmdSet(CmdSet):
    key = "Equipment"

    def at_cmdset_creation(self):
        self.add(CmdGet())
        self.add(CmdDrop())
        self.add(CmdPut())
        self.add(CmdStore())
        self.add(CmdAttach())
        self.add(CmdDetach())
        self.add(CmdGive())
        self.add(CmdThrow())
        self.add(CmdTie())
        self.add(CmdUntie())
        self.add(CmdInventory())
        self.add(CmdHold())
        self.add(CmdEquip())
        self.add(CmdUnequip())


__all__ = ["CmdDrop", "CmdEquip", "CmdGet", "CmdGive", "CmdHold", "CmdInventory", "CmdPut", "CmdStore", "CmdThrow", "CmdTie", "CmdUnequip", "CmdUntie", "EquipmentCmdSet"]
