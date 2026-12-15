from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.health import ConditionType, Stage, register

register(
    ConditionType(
        key="test_fever",
        name="fever",
        cured="The fever breaks.",
        stages=(
            Stage("mild", "You feel feverish.", onset="You start to feel feverish.", easing="Your fever eases.",
                  effects={"per_hour": {"thirst": 4.0}, "movement_factor": 1.5}),
            Stage("high", "You are burning with fever.", onset="Your fever soars and you pass out.",
                  effects={"unconscious": True}),
            Stage("fatal", "", effects={"lethal": True}),
        ),
    )
)


class TestHealth(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="person", location=self.room1)
        self.person.msg = lambda *args, **kwargs: self.messages.append(args[0] if args else kwargs.get("text"))
        self.messages = []

    def test_starts_healthy(self):
        self.assertEqual(self.person.health.active(), [])
        self.assertEqual(self.person.health.movement_factor, 1.0)

    def test_onset_easing_and_cure_are_told(self):
        health = self.person.health
        health.set_stage("test_fever", 0)
        health.set_stage("test_fever", 0)
        self.assertEqual(self.messages, ["You start to feel feverish."])
        health.set_stage("test_fever", 1)
        health.set_stage("test_fever", 0)
        health.set_stage("test_fever", None)
        self.assertIn("Your fever eases.", self.messages)
        self.assertEqual(self.messages[-1], "The fever breaks.")
        self.assertFalse(health.has("test_fever"))

    def test_effects_apply(self):
        self.person.health.set_stage("test_fever", 0)
        self.assertEqual(self.person.health.movement_factor, 1.5)
        self.assertEqual(self.person.health.labels(), ["You feel feverish."])
        self.person.health.tick(0.5)
        self.assertAlmostEqual(self.person.thirst.value, 2.0)

    def test_unconscious_stage_knocks_out_and_coming_to_is_told(self):
        self.person.health.set_stage("test_fever", 1)
        self.assertTrue(self.person.is_unconscious)
        self.assertTrue(self.person.is_resting)
        self.assertFalse(self.person.move_to(self.room2, move_type="traverse"))
        self.person.health.set_stage("test_fever", 0)
        self.assertFalse(self.person.is_unconscious)
        self.assertIn("You come to.", self.messages)

    def test_lethal_stage_kills_on_tick(self):
        self.person.health.set_stage("test_fever", 2)
        self.person.health.tick(0.1)
        self.assertTrue(self.person.is_dead)

    def test_conditions_can_sit_on_a_part(self):
        self.person.health.set_stage("test_fever", 0, part="left hand")
        self.assertTrue(self.person.health.has("test_fever", part="left hand"))
        self.assertFalse(self.person.health.has("test_fever"))

    def test_revive_clears_conditions(self):
        self.person.health.set_stage("test_fever", 0)
        self.person.reset_survival_stats()
        self.assertEqual(self.person.health.active(), [])
