"""How far a voice carries."""

from unittest.mock import patch

from evennia.utils.test_resources import EvenniaCommandTest

from world.geography import proximity
from world.geography.lattice import Hex
from world.geography.places import ensure_area
from world.geography.speech import CmdShout, CmdWhisper
from world.geography.worldmap import seed_starter_map


class TestVoices(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def setUp(self):
        super().setUp()
        seed_starter_map()
        self.area = ensure_area(Hex(0, 0))
        self.north = ensure_area(Hex(0, -1))
        for char in (self.char1, self.char2):
            char.stop_metabolism()
            char.move_to(self.area, quiet=True, move_type="teleport")

    def heard(self, command, args):
        with patch.object(self.char2, "msg") as msg:
            answer = self.call(command, args)
        return answer, " ".join(str(call.args[0]) for call in msg.call_args_list if call.args)

    def test_a_whisper_reaches_only_those_by_you(self):
        answer, heard = self.heard(CmdWhisper(), "psst")
        self.assertIn("nobody close enough", answer)
        self.assertEqual(heard, "")
        proximity.approach(self.char1, self.char2)
        answer, heard = self.heard(CmdWhisper(), "psst")
        self.assertIn('You whisper to Char2, "psst"', answer)
        self.assertIn('whispers, "psst"', heard)

    def test_whispering_to_someone_far_off(self):
        self.assertIn("too far away", self.call(CmdWhisper(), "Char2 = psst"))

    def test_a_shout_reaches_the_next_area_with_its_direction(self):
        _answer, heard = self.heard(CmdShout(), "over {here} $you()")
        self.assertIn('shouts, "over {here} $you()"', heard)
        self.char2.move_to(self.north, quiet=True, move_type="teleport")
        _answer, heard = self.heard(CmdShout(), "help")
        self.assertIn('Someone shouts from the south, "help"', heard)

    def test_a_shout_wakes_sleepers(self):
        self.char2.sleep.value = 30
        self.char2.fall_asleep()
        self.call(CmdWhisper(), "psst")
        self.assertTrue(self.char2.is_asleep)
        self.call(CmdShout(), "wolves!")
        self.assertFalse(self.char2.is_asleep)

    def test_dead_tired_someone_sleeps_on(self):
        self.char2.sleep.value = 60
        self.char2.fall_asleep()
        self.call(CmdShout(), "wolves!")
        self.assertTrue(self.char2.is_asleep)
