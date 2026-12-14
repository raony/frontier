from .hold import CmdHold
from .equip import CmdEquip, CmdUnequip
from evennia import CmdSet

class HoldCmdSet(CmdSet):
    key = "Hold"

    def at_cmdset_creation(self):
        self.add(CmdHold())
        self.add(CmdEquip())
        self.add(CmdUnequip())

__all__ = [
    'HoldCmdSet',
    'CmdHold',
    'CmdEquip',
    'CmdUnequip',
]