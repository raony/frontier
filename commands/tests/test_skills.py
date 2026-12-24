"""Skills are numbers inside, bands to the player, and grow with practice."""

from unittest.mock import patch

from evennia.utils.test_resources import EvenniaCommandTest

from commands.skills import CmdCreateSkill, CmdSetSkill, CmdSkills
from typeclasses.skills import LEARNING_HOURS, MASTERY
from world.actions.seek import practise, skill_value


class TestSkills(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def test_levels_stored_as_words_still_count(self):
        self.char1.db.skills = {"foraging": "journeyman"}
        self.assertEqual(skill_value(self.char1, "foraging"), 2.0)
        self.assertEqual(self.char1.get_skill_level_label("foraging"), "journeyman")
        self.assertEqual(self.char1.get_skill_level_label("cooking"), "untrained")

    def test_players_see_bands(self):
        self.char1.set_skill_value("time_keeping", 1.9)
        shown = self.call(CmdSkills(), "")
        self.assertIn("Time Keeping", shown)
        self.assertIn("novice", shown)
        self.assertNotIn("1.9", shown)

    def test_builders_set_a_level(self):
        self.call(CmdCreateSkill(), "tanning")
        self.call(CmdSetSkill(), "me = tanning : master")
        self.assertEqual(self.char1.get_skill_value("tanning"), 3.0)

    def test_practice_tells_of_a_new_level(self):
        with patch.object(self.char1, "msg") as msg:
            self.char1.practise("foraging", LEARNING_HOURS / 2)
            msg.assert_not_called()
            self.char1.practise("foraging", LEARNING_HOURS / 2)
        self.assertIn("foraging you are now a novice", msg.call_args.args[0])

    def test_practice_teaches_ever_more_slowly_up_to_mastery(self):
        self.char1.practise("foraging", 10)
        first = self.char1.get_skill_value("foraging")
        self.char1.set_skill_value("foraging", 2)
        self.char1.practise("foraging", 10)
        self.assertLess(self.char1.get_skill_value("foraging") - 2, first / 5)
        self.char1.practise("foraging", 100000)
        self.assertEqual(self.char1.get_skill_value("foraging"), MASTERY)

    def test_looking_hard_sharpens_perception_up_to_a_point(self):
        practise(self.char1, "searching", 600)
        self.assertGreater(self.char1.perception, 1.0)
        self.assertLess(self.char1.perception, 1.01)
        practise(self.char1, "searching", 60 * 100000)
        self.assertLessEqual(self.char1.perception, 1.5)
