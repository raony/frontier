"""Tests for foraging and the physical builder commands."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from commands.forage import FORAGE_MINUTES, CmdForage, Forage
from commands.weight import CmdSetPhysical
from world.actions import real_seconds
from world.actions.commands import CmdStop


class TestForage(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.bush = create_object("typeclasses.resources.Resource", key="bush", location=self.room1)
        self.bush.db.abundance = 1
        self.bush.db.yields = "blackberries"

    def forage(self, roll=0.0):
        """Start foraging, then let the search time pass; return what the forager was told."""
        self.call(CmdForage(), "", "You start searching the area for something to eat.")
        action = self.char1.actions.current
        self.assertIsInstance(action, Forage)
        self.assertAlmostEqual(action.interval * action.step_ticks, real_seconds(FORAGE_MINUTES * 60), delta=action.step_ticks)
        with patch("world.actions.seek.random", return_value=roll), patch.object(self.char1, "msg") as msg:
            action.finish_step()
        self.assertIsNone(self.char1.actions.current)
        return " ".join(str(call.args[0] if call.args else call.kwargs.get("text")) for call in msg.call_args_list)

    def test_nothing_to_forage(self):
        self.bush.delete()
        self.assertIn("You find nothing edible here.", self.forage())

    def test_failure(self):
        self.assertIn("You search around but find nothing this time.", self.forage(roll=0.99))

    def test_success_puts_food_in_hand_and_depletes(self):
        self.assertIn("blackberries", self.forage())
        food = self.char1.held_items.all[0]
        self.assertEqual(food.key, "blackberries")
        self.assertEqual(food.food.calories, 5 * (1 + 0 + 1))
        self.assertTrue(self.bush.is_depleted)
        self.assertIn("You find nothing edible here.", self.forage())

    def test_needs_a_free_hand(self):
        for key in ("stick", "stone"):
            create_object("typeclasses.objects.Item", key=key, location=self.room1).move_to(self.char1, quiet=True)
        self.call(CmdForage(), "", "Your hands are full.")
        self.assertIsNone(self.char1.actions.current)

    def test_foraging_tires(self):
        before = self.char1.tiredness.value
        self.forage()
        self.assertGreater(self.char1.tiredness.value, before)

    def test_foraging_is_strenuous(self):
        self.assertFalse(self.char1.is_active)
        self.call(CmdForage(), "")
        self.assertTrue(self.char1.is_active)

    def test_stop_gives_up(self):
        self.call(CmdForage(), "")
        self.call(CmdStop(), "", "You stop foraging.")
        self.assertIsNone(self.char1.actions.current)
        self.call(CmdStop(), "", "You aren't doing anything.")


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
