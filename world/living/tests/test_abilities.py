from evennia import create_object
from evennia.utils.test_resources import EvenniaCommandTest, EvenniaTest

from world.living.abilities import describe
from world.living.commands.abilities import CmdAbilities, CmdSetAbility


class TestAbilities(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="alice", location=self.room1)
        self.horse = create_object("world.creatures.animals.Horse", key="horse", location=self.room1)

    def test_people_are_average_and_kinds_have_their_own_baseline(self):
        self.assertEqual(self.person.strength, 1.0)
        self.assertEqual(self.horse.strength, 5.0)
        self.assertEqual(self.horse.endurance, 4.0)

    def test_an_individual_can_differ(self):
        self.person.abilities.set("perception", 1.4)
        self.assertEqual(self.person.perception, 1.4)
        self.person.abilities.reset("perception")
        self.assertEqual(self.person.perception, 1.0)

    def test_strength_sets_what_can_be_held_and_carried(self):
        self.assertEqual(self.person.carry_capacity, 20000)
        self.assertEqual(self.horse.carry_capacity, 100000)
        self.person.abilities.set("strength", 1.5)
        self.assertEqual(self.person.carry_capacity, 30000)
        self.assertEqual(self.person.holding_strength, 15000)

    def test_endurance_makes_moving_less_tiring(self):
        before = self.person.movement_cost(1.0)
        self.person.abilities.set("endurance", 2.0)
        self.assertAlmostEqual(self.person.movement_cost(1.0), before / 2)

    def test_conditions_weaken_abilities_down_to_a_floor(self):
        from world.health import ConditionType, Stage, register

        register(ConditionType(key="test weakness", name="weakness", stages=(
            Stage("mild", "", effects={"abilities": {"strength": 0.5}}),
            Stage("severe", "", effects={"abilities": {"strength": 0.1, "perception": 0.8}}),
        )))
        self.person.abilities.set("strength", 1.2)
        self.person.health.set_stage("test weakness", 0)
        self.assertAlmostEqual(self.person.strength, 0.6)
        self.assertAlmostEqual(self.person.abilities.natural("strength"), 1.2)
        self.assertEqual(self.person.carry_capacity, 12000)
        self.person.health.set_stage("test weakness", 1)
        self.assertAlmostEqual(self.person.strength, 1.2 * 0.25)
        self.assertAlmostEqual(self.person.perception, 0.8)
        self.assertFalse(self.person.abilities.weakened("agility"))
        self.person.health.set_stage("test weakness", None)
        self.assertAlmostEqual(self.person.strength, 1.2)

    def test_described_in_words(self):
        self.assertEqual(describe(1.0), "average")
        self.assertEqual(describe(0.5), "very poor")
        self.assertEqual(describe(3.0), "exceptional")


class TestAbilityCommands(EvenniaCommandTest):
    character_typeclass = "world.living.people.Person"

    def test_shows_words_not_numbers(self):
        out = self.call(CmdAbilities(), "")
        self.assertIn("Perception", out)
        self.assertIn("average", out)
        self.assertNotIn("1.0", out)
        self.assertNotIn("weakened", out)

    def test_shows_what_is_weakened(self):
        self.char1.thermal.core = 31
        out = self.call(CmdAbilities(), "")
        self.assertIn("poor (weakened)", out)

    def test_set_ability(self):
        self.call(CmdSetAbility(), "Char = perception : 1.5", "Char's perception is now 1.50.")
        self.assertEqual(self.char1.perception, 1.5)
        self.call(CmdSetAbility(), "Char = luck : 2", "Abilities are strength, endurance, agility, perception.")
        self.call(CmdSetAbility(), "Char = strength : -1", "The value must be a number above zero.")
        self.call(CmdSetAbility(), "Char = perception : reset", "Char's perception is now 1.00.")
