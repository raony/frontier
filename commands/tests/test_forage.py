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
        self.assertEqual(food.food.calories, 40)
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


class TestForageForAWhile(EvenniaCommandTest):
    """`forage 1h`: search after search until the time is up."""

    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.char1.stop_metabolism()
        self.bush = create_object("typeclasses.resources.Resource", key="bush", location=self.room1)
        self.bush.db.abundance = 10
        self.bush.db.yields = "blackberries"
        self.backpack = create_object("typeclasses.objects.Backpack", key="backpack", location=self.char1)
        self.char1.equipment.add(self.backpack)
        self.clock = patch("world.gameclock.now_seconds", return_value=1000.0)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)

    def search(self, roll):
        action = self.char1.actions.current
        self.now.return_value += FORAGE_MINUTES * 60
        with patch("world.actions.seek.random", return_value=roll):
            action.finish_step()

    def test_keeps_searching_puts_finds_away_and_stops_when_the_time_is_up(self):
        self.call(
            CmdForage(),
            "30m",
            "You start searching the area for something to eat.|You mean to keep at it for about 30 minutes (5 min real time).",
        )
        self.search(0.99)
        self.assertIsNotNone(self.char1.actions.current)
        self.search(0.0)
        self.assertEqual([obj.key for obj in self.backpack.contents], ["blackberries"])
        self.assertEqual(self.char1.held_items.all, [])
        with patch.object(self.room1, "msg_contents") as told:
            self.search(0.0)
        self.assertIsNone(self.char1.actions.current)
        self.assertIn("$You() $conj(finish) foraging.", [call.args[0] for call in told.call_args_list])
        self.assertEqual(len(self.backpack.contents), 2)

    def test_picked_clean_ends_it(self):
        self.bush.db.abundance = 1
        self.call(CmdForage(), "2h")
        self.search(0.0)
        self.search(0.0)
        self.assertIsNone(self.char1.actions.current)

    def test_how_long(self):
        self.call(CmdForage(), "a while", "Forage for how long? For example: forage 4h, forage until dusk.")
        self.call(CmdForage(), "5m", "That alone takes about 10 minutes.")
        self.call(CmdForage(), "30h", "You can't plan that far ahead; a day at most.")
        self.assertIsNone(self.char1.actions.current)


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
