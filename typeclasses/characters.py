"""
Characters

Characters are (by default) Objects setup to be puppeted by Accounts.
They are what you "see" in game. The Character class in this module
is setup to be the "default" character type created by the default
creation commands.

"""

from commands.default_cmdsets import CharacterCmdSet
from typeclasses.objects import Object
from world.equipment.stacking import called, is_stack
from world.physical.container import is_container
from world.living.people import Person
from world.utils import null_func
from world.living.commands import LivingBuilderCmdSet


class Character(Person):
    """Represents the in-game character entity."""

    def at_object_creation(self):
        super().at_object_creation()
        self.load_cmdset()

    def at_post_puppet(self, *args, **kwargs):
        if self.account.permissions.check("Builder"):
            self.cmdset.add(LivingBuilderCmdSet)

    def at_post_unpuppet(self, *args, **kwargs):
        self.cmdset.remove(LivingBuilderCmdSet)

    def load_cmdset(self):
        getattr(super(), "load_cmdset", null_func)()
        if not self.cmdset.has(CharacterCmdSet):
            self.cmdset.add_default(CharacterCmdSet, persistent=True)

    def clear_cmdset(self):
        getattr(super(), "clear_cmdset", null_func)()
        self.cmdset.remove_default()

    def quiet_search_item(self, key:str, **kwargs) -> Object | None:
        return self.quiet_search(key, **kwargs)

    def search_item(self, key: str, search_location=True, search_containers=True) -> Object | None:
        """Search for an item in the character's location and containers; one of a stack."""

        candidates = self.contents + (self.location.contents if search_location else [])
        result = self.quiet_search_item(key, candidates=candidates)
        if result:
            return called(self, key, result)[-1] if is_stack(result) else result

        if search_containers:
            for obj in candidates:
                if is_container(obj):
                    result = self.recursive_search_item(key, obj)
                    if result:
                        return result
        return None

    def recursive_search_item(self, key: str, container: Object) -> Object | None:
        result = self.quiet_search_item(key, candidates=container.contents)
        if result:
            return result

        for obj in container.contents:
            if is_container(obj):
                result = self.recursive_search_item(key, obj)
                if result:
                    return result
        return None