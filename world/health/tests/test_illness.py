"""Catching something, and how it runs its course."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.health.illness import FEVER, STOMACH, feel_the_cold


class TestIllness(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="patient", location=self.room1)
        self.illness = self.person.illness

    def run_hours(self, hours, step=1.0):
        stages = []
        for _ in range(int(hours / step)):
            with patch("world.health.illness.random.random", return_value=0.99):
                self.illness.tick(step)
            stages.append(self.person.health.stage_of(STOMACH.key))
        return stages

    def test_sets_in_later_gets_worse_and_passes(self):
        self.illness.catch(STOMACH.key, peak=0.6)
        self.assertFalse(self.person.health.has(STOMACH.key))
        stages = self.run_hours(80)
        self.assertIsNone(stages[0])
        self.assertIn(0, stages)
        self.assertIn(1, stages)
        self.assertNotIn(2, stages)
        self.assertIsNone(stages[-1])
        self.assertEqual(self.illness.caught, [])

    def test_never_twice_at_once(self):
        self.assertTrue(self.illness.catch(STOMACH.key))
        self.assertFalse(self.illness.catch(STOMACH.key))

    def test_risk_is_a_matter_of_luck_and_of_the_state_you_are_in(self):
        with patch("world.health.illness.random.random", return_value=0.11):
            self.assertFalse(self.illness.risk(STOMACH.key, 0.1))
            self.person.tiredness.value = 70
            self.assertTrue(self.illness.risk(STOMACH.key, 0.1))

    def test_lying_down_helps(self):
        standing = self.illness.pace()
        self.person.start_resting()
        self.assertGreater(self.illness.pace(), standing)

    def test_throwing_up_loses_what_you_ate(self):
        self.person.hunger.gut = 900
        self.illness.throw_up()
        self.assertAlmostEqual(self.person.hunger.gut, 300)

    def test_it_weakens_and_dries_you_out(self):
        self.person.health.set_stage(STOMACH.key, 1)
        self.assertLess(self.person.strength, 1.0)
        before = self.person.thirst.value
        self.person.health.tick(1)
        self.assertGreater(self.person.thirst.value, before + 100)

    def test_cold_and_wet_brings_a_fever(self):
        with patch("world.health.illness.random.random", return_value=0.0):
            feel_the_cold(self.person, 1)
            self.assertEqual(self.illness.caught, [])
            self.room1.temperature = 2
            self.person.wet.skin = 1.0
            feel_the_cold(self.person, 1)
        self.assertEqual(self.illness.caught, [FEVER.key])

    def test_reset_clears_it(self):
        self.illness.catch(FEVER.key)
        self.person.reset_survival_stats()
        self.assertEqual(self.illness.caught, [])
