"""Wood cut from trees, and the bark and stalks that fibres are made of."""

from evennia import AttributeProperty

from world.woodwork.species import species_of

from .objects import Item

CATEGORY = "wood"


class Timber(Item):
    """A piece of wood of some kind of tree (`wood`), named and as heavy as its kind."""

    noun = "piece of wood"
    burns_for = 1800
    wood = AttributeProperty(default=None, category=CATEGORY)

    def set_wood(self, key: str) -> None:
        self.wood = key
        self.key = f"{key} {self.noun}"
        self.weight.value = round(self.default_weight * species_of(self).density)

    @property
    def fuel_value(self) -> float:
        """Game seconds it burns for on a fire."""
        species = species_of(self)
        return self.burns_for * (species.burns if species else 1.0)


class Log(Timber):
    """A length of trunk, too heavy to go far with."""

    noun = "log"
    conspicuous = True
    ties_alone = True
    burns_for = 4 * 3600
    default_weight = 30000
    default_volume = 40000


class Pole(Timber):
    """A straight young stem, trimmed."""

    noun = "pole"
    stackable = True
    default_weight = 2500
    default_volume = 3500


class Plank(Timber):
    """Split off a log and hewn flat."""

    noun = "plank"
    stackable = True
    default_weight = 5000
    default_volume = 7000


class Bark(Item):
    """Long strips of inner bark."""

    stackable = True
    default_weight = 400
    default_volume = 1200


class Stalks(Item):
    """Nettles or reeds, before the fibres are beaten out of them."""

    stackable = True
    default_weight = 500
    default_volume = 2500
