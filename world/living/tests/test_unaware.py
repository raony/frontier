from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest

from world.living.commands.unaware import CmdUnaware, UnawareCmdSet


class TestUnaware(EvenniaCommandTest):
    """Asleep or out cold you notice nothing and can only wake."""

    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        self.char1.stop_metabolism()
        self.other = create_object("world.living.people.Person", key="watcher", location=self.room1)
        self.other.stop_metabolism()

    def test_asleep_you_get_only_the_wake_commands(self):
        self.char1.sleep.value = 20
        self.char1.fall_asleep()
        self.assertFalse(self.char1.is_aware)
        self.assertTrue(self.char1.cmdset.has(UnawareCmdSet))
        self.call(CmdUnaware(), "", "You are asleep. (Type 'wake' to wake up.)")
        self.char1.stop_resting()
        self.assertTrue(self.char1.is_aware)
        self.assertFalse(self.char1.cmdset.has(UnawareCmdSet))

    def test_asleep_you_miss_what_others_do(self):
        self.char1.sleep.value = 20
        self.char1.fall_asleep()
        with patch("evennia.objects.objects.DefaultObject.msg", autospec=True) as delivered:
            self.room1.msg_contents("$You() $conj(wave).", from_obj=self.other, exclude=(self.other,))
            self.char1.msg("You feel cold.")
        texts = [
            call.args[1] if len(call.args) > 1 else call.kwargs.get("text")
            for call in delivered.call_args_list
            if call.args[0] == self.char1
        ]
        self.assertEqual(texts, ["You feel cold."])

    def test_asleep_you_see_nothing(self):
        self.char1.sleep.value = 20
        self.char1.fall_asleep()
        self.assertEqual(self.char1.at_look(self.room1), "You see nothing; you are not awake.")

    def test_out_cold_you_cannot_even_wake(self):
        self.char1.tiredness.value = 100
        self.assertTrue(self.char1.cmdset.has(UnawareCmdSet))
        self.call(CmdUnaware(), "", "You are out cold.")
        self.char1.wake_up()
        self.assertFalse(self.char1.cmdset.has(UnawareCmdSet))

    def test_a_condition_that_knocks_you_out(self):
        self.char1.health.set_stage("dehydration", 3)
        self.assertTrue(self.char1.cmdset.has(UnawareCmdSet))
        self.char1.health.set_stage("dehydration", None)
        self.assertFalse(self.char1.cmdset.has(UnawareCmdSet))
