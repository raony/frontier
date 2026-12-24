"""Those who know the body notice thirst and hunger coming."""

from evennia.utils.test_resources import EvenniaCommandTest

from world.living.commands.status import CmdStatus


class TestEarlySigns(EvenniaCommandTest):
    character_typeclass = "typeclasses.characters.Character"

    def test_only_with_the_healing_skill_and_only_before_it_is_felt(self):
        thirst = self.char1.thirst
        thirst.value = 400
        self.assertEqual(thirst.level, 0)
        self.assertEqual(thirst.sign, "")
        self.char1.set_skill_value("healing", 1)
        self.assertIn("Thirst: quenched, though your lips are a little dry", self.call(CmdStatus(), ""))
        thirst.value = 100
        self.assertEqual(thirst.sign, "")
        thirst.value = 700
        self.assertEqual(thirst.sign, "")
