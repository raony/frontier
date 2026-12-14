"""Tests for foraging and the physical builder commands."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from commands.forage import CmdForage
from commands.weight import CmdSetPhysical


class TestForage(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.bush = create_object("typeclasses.resources.Resource", key="bush", location=self.room1)
        self.bush.db.abundance = 1
        self.bush.db.yields = "blackberries"

    def test_nothing_to_forage(self):
        self.bush.delete()
        self.call(CmdForage(), "", "You find nothing edible here.")

    def test_failure(self):
        with patch("commands.forage.random", return_value=0.99):
            self.call(CmdForage(), "", "You search around but find nothing this time.")

    def test_success_puts_food_in_hand_and_depletes(self):
        with patch("commands.forage.random", return_value=0.0):
            self.call(CmdForage(), "", "You find blackberries.")
        food = self.char1.held_items.all[0]
        self.assertEqual(food.key, "blackberries")
        self.assertEqual(food.food.calories, 5 * (1 + 0 + 1))
        self.assertTrue(self.bush.is_depleted)
        self.call(CmdForage(), "", "You find nothing edible here.")

    def test_needs_a_free_hand(self):
        for key in ("stick", "stone"):
            create_object("typeclasses.objects.Item", key=key, location=self.room1).move_to(self.char1, quiet=True)
        self.call(CmdForage(), "", "Your hands are full.")

    def test_foraging_tires(self):
        before = self.char1.tiredness.value
        self.call(CmdForage(), "")
        self.assertGreater(self.char1.tiredness.value, before)


class TestSetPhysical(EvenniaCommandTest):
    def setUp(self):
        super().setUp()
        self.rock = create_object("typeclasses.objects.Item", key="rock", location=self.room1)

    def test_set_weight(self):
        self.call(CmdSetPhysical(), "rock = 1500", "rock", cmdstring="@setweight")
        self.assertEqual(self.rock.weight.value, 1500)

    def test_set_volume(self):
        self.call(CmdSetPhysical(), "rock = 600", "rock", cmdstring="@setvolume")
        self.assertEqual(self.rock.volume.value, 600)

    def test_rejects_garbage(self):
        self.call(CmdSetPhysical(), "rock = heavy", "heavy is not a number.", cmdstring="@setweight")
