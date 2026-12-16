from .drink import CmdDrink
from .eat import CmdEat
from .rest import CmdRest
from .sleep import CmdSleep
from .stand import CmdStand
from .status import CmdStatus
from .kill import CmdKill
from .reset import CmdResetChar
from .darkvision import CmdDarkvision
from evennia import CmdSet

class AliveCmdSet(CmdSet):
    """
    Commands available only to living characters.
    """

    key = "AliveCharacter"

    def at_cmdset_creation(self):
        self.add(CmdEat())
        self.add(CmdDrink())
        self.add(CmdRest())
        self.add(CmdSleep())
        self.add(CmdStand())
        self.add(CmdStatus())

class LivingBuilderCmdSet(CmdSet):

    key = "LivingBuilderCharacter"

    def at_cmdset_creation(self):
        self.add(CmdResetChar())
        self.add(CmdKill())
        self.add(CmdDarkvision())

__all__ = ["CmdDrink", "CmdEat", "CmdRest", "CmdSleep", "CmdStand", "CmdStatus", "AliveCmdSet", "LivingBuilderCmdSet"]