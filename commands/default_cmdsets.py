"""
Command sets

All commands in the game must be grouped in a cmdset.  A given command
can be part of any number of cmdsets and cmdsets can be added/removed
and merged onto entities at runtime.

To create new commands to populate the cmdset, see
`commands/command.py`.

This module wraps the default command sets of Evennia; overloads them
to add/remove commands from the default lineup. You can create your
own cmdsets by inheriting from them or directly from `evennia.CmdSet`.

"""

from evennia import default_cmds
from .skills import CmdSkills, CmdCreateSkill, CmdSetSkill
from .resources import CmdCreateResource
from .time import CmdSetDateTime, CmdSetTime, CmdUptime
from .gametime import CmdDate, CmdTime
from world.body.commands import CmdRestoreBody, CmdSever
from world.actions.commands import ActionCmdSet
from world.geography.commands import GeographyCmdSet
from world.climate.commands import ClimateCmdSet
from world.light.commands import LightCmdSet
from world.temperature.commands import CmdTemperature
from world.creatures.commands import CmdDismount, CmdLead, CmdMount, CmdRelease
from .external import CmdMakeExternal
from .hex import CmdSetHex
from .weight import CmdSetPhysical
from .forage import CmdForage
from .cooking import CookingCmdSet
from .healing import HealingCmdSet
from .fighting import FightingCmdSet
from .hunting import HuntingCmdSet
from .woodwork import WoodworkCmdSet
from world.living.commands.abilities import CmdAbilities, CmdSetAbility
from world.physical.commands import CmdFill, CmdEmpty


class CharacterCmdSet(default_cmds.CharacterCmdSet):
    """Restore default Evennia character command set as baseline."""

    key = "DefaultCharacter"

    def at_cmdset_creation(self):
        super().at_cmdset_creation()
        self.add(CmdCreateSkill())
        self.add(CmdSetSkill())
        self.add(CmdAbilities())
        self.add(CmdSetAbility())
        self.add(CmdCreateResource())
        self.add(CmdSetDateTime())
        self.add(CmdSetTime())
        self.remove(default_cmds.CmdTime)
        self.add(CmdUptime())
        self.add(CmdTime())
        self.add(CmdDate())
        self.add(CmdSever())
        self.add(LightCmdSet)
        self.add(GeographyCmdSet)
        self.add(ActionCmdSet)
        self.add(CmdLead())
        self.add(CmdRelease())
        self.add(CmdMount())
        self.add(CmdDismount())
        self.add(CmdRestoreBody())
        self.add(CmdMakeExternal())
        self.add(CmdSetHex())
        self.add(ClimateCmdSet)
        self.add(CmdSetPhysical())
        self.add(CmdTemperature())
        self.add(CmdForage())
        self.add(HuntingCmdSet)
        self.add(WoodworkCmdSet)
        self.add(CookingCmdSet)
        self.add(HealingCmdSet)
        self.add(FightingCmdSet)
        self.add(CmdSkills())
        self.add(CmdFill())
        self.add(CmdEmpty())


class AccountCmdSet(default_cmds.AccountCmdSet):
    """
    This is the cmdset available to the Account at all times. It is
    combined with the `CharacterCmdSet` when the Account puppets a
    Character. It holds game-account-specific commands, channel
    commands, etc.
    """

    key = "DefaultAccount"

    def at_cmdset_creation(self):
        """
        Populates the cmdset
        """
        super().at_cmdset_creation()


class UnloggedinCmdSet(default_cmds.UnloggedinCmdSet):
    """
    Command set available to the Session before being logged in.  This
    holds commands like creating a new account, logging in, etc.
    """

    key = "DefaultUnloggedin"

    def at_cmdset_creation(self):
        """
        Populates the cmdset
        """
        super().at_cmdset_creation()


class SessionCmdSet(default_cmds.SessionCmdSet):
    """
    This cmdset is made available on Session level once logged in. It
    is empty by default.
    """

    key = "DefaultSession"

    def at_cmdset_creation(self):
        super().at_cmdset_creation()
