"""Waking: worn out you can't at will, discomfort wakes you, a failing body doesn't."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from world.living import selfcare, waking
from world.living.commands.stand import CmdStand


class WakingTestCase(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.char1.stop_metabolism()
        self.char2.stop_metabolism()

    def fall_asleep(self, owed=20):
        self.char1.sleep.value = owed
        self.char1.fall_asleep()


class TestWakingAtWill(WakingTestCase):
    def test_after_an_ordinary_day_you_can(self):
        self.fall_asleep(20)
        self.call(CmdStand(), "", "You wake up.|You stand up.", cmdstring="wake")

    def test_worn_out_you_cannot_until_you_slept_some_off(self):
        self.fall_asleep(40)
        self.call(CmdStand(), "", "You are too tired to wake.", cmdstring="wake")
        self.assertTrue(self.char1.is_asleep)
        self.char1.sleep.value = 23
        self.call(CmdStand(), "", "You wake up.", cmdstring="wake")

    def test_a_failing_body_makes_it_harder(self):
        self.fall_asleep(15)
        self.char1.thirst.value = 0.11 * 60000
        self.call(CmdStand(), "", "You try to wake, but your mind won't clear.", cmdstring="wake")

    def test_the_time_to_get_up_waits_for_you(self):
        self.fall_asleep(40)
        self.char1.lie_until(0)
        self.char1.metabolism_tick(0.1)
        self.assertTrue(self.char1.is_asleep)
        self.char1.sleep.value = 20
        self.char1.metabolism_tick(0.1)
        self.assertFalse(self.char1.is_resting)


class TestDiscomfort(WakingTestCase):
    def test_growing_thirst_wakes_you(self):
        self.fall_asleep()
        self.char1.thirst.value = 2000
        with patch.object(self.char1, "msg") as msg:
            self.char1.metabolism_tick(0.1)
        self.assertFalse(self.char1.is_asleep)
        self.assertTrue(self.char1.is_resting)
        self.assertIn("Your mouth is parched.", [call.args[0] for call in msg.call_args_list if call.args])

    def test_what_troubled_you_already_lets_you_sleep(self):
        self.char1.thirst.value = 2000
        self.fall_asleep()
        self.char1.metabolism_tick(0.1)
        self.assertTrue(self.char1.is_asleep)

    def test_cold_wakes_you(self):
        self.fall_asleep()
        self.room1.temperature = -10
        self.char1.metabolism_tick(0.1)
        self.assertFalse(self.char1.is_asleep)

    def test_dead_tired_you_sleep_through_it(self):
        self.fall_asleep(60)
        self.char1.thirst.value = 2000
        self.char1.metabolism_tick(0.1)
        self.assertTrue(self.char1.is_asleep)

    def test_severe_thirst_dulls_you_instead(self):
        self.fall_asleep(22)
        self.char1.thirst.value = 0.11 * 60000
        self.char1.metabolism_tick(0.1)
        self.assertTrue(self.char1.is_asleep)

    def test_left_idle_you_drink_and_go_back_to_sleep(self):
        skin = create_object("world.physical.liquid.Waterskin", key="waterskin", location=self.char1)
        water = create_object("world.physical.liquid.Water", key="water", location=skin)
        water.weight.value = 900
        self.fall_asleep()
        self.char1.thirst.value = 2000
        with patch.object(type(self.char1), "idle_time", 9999):
            self.char1.metabolism_tick(0.1)
        self.assertIsNone(skin.liquid)
        self.assertTrue(self.char1.is_asleep)

    def test_getting_up_ends_the_night(self):
        self.fall_asleep()
        self.char1.thirst.value = 2000
        waking.stir(self.char1)
        self.char1.stop_resting()
        with patch.object(type(self.char1), "idle_time", 9999):
            self.assertFalse(selfcare.go_back_to_sleep(self.char1))


class TestShakingSomeoneAwake(WakingTestCase):
    def test_gets_through_deep_sleep(self):
        self.char2.sleep.value = 40
        self.char2.fall_asleep()
        self.call(CmdStand(), self.char2.key, "You shake Char2", cmdstring="wake")
        self.assertFalse(self.char2.is_asleep)

    def test_not_asleep(self):
        self.call(CmdStand(), self.char2.key, "Char2", cmdstring="wake")

    def test_out_cold(self):
        self.char2.tiredness.value = 100
        self.assertIn("doesn't wake", self.call(CmdStand(), self.char2.key, cmdstring="wake"))
