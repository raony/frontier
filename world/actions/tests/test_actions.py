from unittest.mock import patch

from django.conf import settings
from evennia import AttributeProperty, create_object
from evennia.utils.test_resources import EvenniaTest

from world.actions import Action, ActionFailed, real_seconds


class Count(Action):
    """Counts to `goal`, one number every game minute."""

    noun = "counting"
    goal = AttributeProperty(default=3)
    reached = AttributeProperty(default=0)

    def at_begin(self):
        if self.goal < 1:
            raise ActionFailed("Nothing to count.")
        return 60

    def at_step(self):
        self.reached += 1
        return 60 if self.reached < self.goal else None


class TestActions(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="counter", location=self.room1)

    def test_real_seconds_follow_the_game_clock(self):
        self.assertEqual(real_seconds(600), round(600 / settings.TIME_FACTOR))
        self.assertEqual(real_seconds(0.1), 1)

    def test_steps_until_done(self):
        action = self.person.actions.start(Count, goal=2)
        self.assertTrue(action.persistent)
        self.assertEqual(action.interval, real_seconds(60))
        action.at_repeat()
        self.assertEqual(self.person.actions.current, action)
        action.at_repeat()
        self.assertIsNone(self.person.actions.current)

    def test_each_step_waits_its_whole_interval(self):
        action = self.person.actions.start(Count, goal=2)
        self.assertAlmostEqual(action.time_until_next_repeat(), real_seconds(60), delta=1)
        action.at_repeat()
        self.assertAlmostEqual(action.time_until_next_repeat(), real_seconds(60), delta=1)

    def test_failing_to_begin_leaves_nothing(self):
        with self.assertRaises(ActionFailed):
            self.person.actions.start(Count, goal=0)
        self.assertFalse(self.person.actions.busy)

    def test_one_action_at_a_time(self):
        first = self.person.actions.start(Count)
        with patch.object(self.room1, "msg_contents") as narrate:
            second = self.person.actions.start(Count, goal=5)
        self.assertIsNone(first.pk)
        self.assertEqual(self.person.actions.current, second)
        self.assertIn("$conj(stop) counting", narrate.call_args.args[0])
        self.assertEqual(len(self.person.scripts.get("action")), 1)

    def test_walking_off_interrupts(self):
        self.person.actions.start(Count)
        self.person.move_to(self.room2, quiet=True)
        self.assertFalse(self.person.actions.busy)

    def test_moving_for_the_action_does_not_interrupt(self):
        action = self.person.actions.start(Count)
        action.traverse(self.exit, self.room2)
        self.assertEqual(self.person.location, self.room2)
        self.assertEqual(self.person.actions.current, action)
        self.assertEqual(action.location_id, self.room2.id)

    def test_resting_interrupts(self):
        self.person.actions.start(Count)
        self.person.start_resting()
        self.assertFalse(self.person.actions.busy)

    def test_dying_interrupts_quietly(self):
        self.person.actions.start(Count)
        with patch.object(self.room1, "msg_contents") as narrate:
            self.person.die()
        self.assertFalse(self.person.actions.busy)
        self.assertFalse(any("stop" in str(call.args[0]) for call in narrate.call_args_list))

    def test_a_step_is_skipped_if_the_actor_was_moved_away(self):
        action = self.person.actions.start(Count)
        action.location_id = self.room2.id
        action.at_repeat()
        self.assertFalse(self.person.actions.busy)
