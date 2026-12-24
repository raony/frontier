from unittest.mock import patch

from django.conf import settings
from evennia import AttributeProperty, create_object
from evennia.commands.cmdhandler import _CMDSET_MERGE_CACHE
from evennia.utils.test_resources import EvenniaTest

from world import gameclock
from world.actions import Action, ActionFailed, RoundFailed, Walk, real_seconds
from world.actions.action import BAR_WIDTH, show_initial_progress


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


class Chop(Count):
    """Tiring work: each number costs 10 tiredness."""

    noun = "chopping"

    def at_step(self):
        self.actor.tiredness.increase(10)
        return super().at_step()


class TestActions(EvenniaTest):
    """The command merge cache matches exits by database id, which tests reuse, so
    each test starts with it empty."""

    exit_typeclass = "typeclasses.exits.Exit"
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="counter", location=self.room1)
        _CMDSET_MERGE_CACHE.clear()

    def test_real_seconds_follow_the_game_clock(self):
        self.assertEqual(real_seconds(600), round(600 / settings.TIME_FACTOR))
        self.assertEqual(real_seconds(0.1), 1)

    def test_steps_until_done(self):
        action = self.person.actions.start(Count, goal=2)
        self.assertTrue(action.persistent)
        action.finish_step()
        self.assertEqual(action.reached, 1)
        self.assertEqual(self.person.actions.current, action)
        action.finish_step()
        self.assertIsNone(self.person.actions.current)

    def test_each_step_waits_its_whole_time_in_ticks(self):
        action = self.person.actions.start(Count, goal=2)
        self.assertEqual(action.step_ticks, real_seconds(60))
        self.assertAlmostEqual(action.time_until_next_repeat(), 1, delta=1)
        action.at_repeat()
        self.assertEqual(action.reached, 0)
        action.finish_step()
        self.assertEqual(action.reached, 1)

    def test_long_steps_tick_the_bar_at_most_bar_width_times(self):
        action = self.person.actions.start(Count, goal=1)
        action.wait(3600)
        self.assertEqual(action.step_ticks, BAR_WIDTH)
        self.assertEqual(action.interval, round(real_seconds(3600) / BAR_WIDTH))
        self.assertAlmostEqual(action.time_until_next_repeat(), action.interval, delta=1)

    def test_progress_prompt(self):
        action = self.person.actions.start(Count, goal=1)
        action.wait(3600)
        self.assertEqual(action.progress_bar(), "X" + "." * (BAR_WIDTH - 1))
        with patch.object(self.person, "msg") as msg:
            for _ in range(BAR_WIDTH // 2):
                action.at_repeat()
        self.assertEqual(msg.call_args.kwargs["prompt"], "Counting " + "." * 6 + "X" + "." * 5)

    def test_the_bar_shows_at_once_after_the_command_speaks(self):
        with patch("world.actions.action.delay") as later:
            action = self.person.actions.start(Count, goal=1)
        self.assertEqual(later.call_args.args[1:], (show_initial_progress, action))
        with patch.object(self.person, "msg") as msg:
            show_initial_progress(action)
        self.assertEqual(msg.call_args.kwargs["prompt"], "Counting X" + "." * (BAR_WIDTH - 1))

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

    def test_walking_through_a_slow_exit_takes_time(self):
        self.exit.travel_minutes = 30
        self.person.execute_cmd("out")
        walk = self.person.actions.current
        self.assertIsInstance(walk, Walk)
        self.assertEqual(self.person.location, self.room1)
        self.assertEqual(walk.progress_label(), "Walking out")
        walk.finish_step()
        self.assertEqual(self.person.location, self.room2)
        self.assertFalse(self.person.actions.busy)

    def test_quick_exits_are_crossed_at_once(self):
        self.person.execute_cmd("out")
        self.assertEqual(self.person.location, self.room2)
        self.assertFalse(self.person.actions.busy)

    def test_walking_stands_you_up_and_out_cold_you_cannot(self):
        self.exit.travel_minutes = 30
        self.person.start_resting()
        self.person.execute_cmd("out")
        self.assertFalse(self.person.is_resting)
        self.assertTrue(self.person.actions.busy)
        self.person.actions.interrupt()
        self.person.tags.add("unconscious", category="living_state")
        self.person.execute_cmd("out")
        self.assertFalse(self.person.actions.busy)

    def test_any_action_stands_you_up_so_it_can_go_on(self):
        self.person.start_resting()
        with patch.object(self.room1, "msg_contents") as narrate:
            action = self.person.actions.start(Count)
        self.assertFalse(self.person.is_resting)
        self.assertIn("$conj(stand) up", narrate.call_args_list[0].args[0])
        action.finish_step()
        self.assertEqual(action.reached, 1)

    def test_out_cold_you_cannot_begin(self):
        self.person.tags.add("unconscious", category="living_state")
        with self.assertRaises(ActionFailed):
            self.person.actions.start(Count)
        self.assertFalse(self.person.actions.busy)

    def test_a_step_is_skipped_if_the_actor_was_moved_away(self):
        action = self.person.actions.start(Count)
        action.location_id = self.room2.id
        action.at_repeat()
        self.assertFalse(self.person.actions.busy)


class TestBreaks(EvenniaTest):
    """Tired from strenuous work, a creature rests a while and then goes on."""

    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="worker", location=self.room1)
        self.person.stop_metabolism()

    def test_tired_you_rest_and_then_go_back_to_work(self):
        self.person.tiredness.value = 20
        action = self.person.actions.start(Chop, goal=3)
        with patch.object(self.person.location, "msg_contents") as told:
            action.finish_step()
        self.assertTrue(action.on_break)
        self.assertTrue(self.person.is_resting)
        self.assertFalse(self.person.is_active)
        self.assertIn("$You() $conj(stop) chopping to rest a while.", told.call_args[0][0])
        self.assertIn("Resting", action.prompt_label())
        self.person.tiredness.tick(1)
        action.finish_step()
        self.assertTrue(action.on_break)
        self.person.tiredness.value = 5
        with patch.object(self.person.location, "msg_contents") as told:
            action.finish_step()
        self.assertFalse(action.on_break)
        self.assertFalse(self.person.is_resting)
        self.assertIn("$conj(go) back to chopping", told.call_args[0][0])
        action.finish_step()
        self.assertEqual(action.reached, 2)

    def test_standing_up_yourself_ends_the_break(self):
        self.person.tiredness.value = 20
        action = self.person.actions.start(Chop, goal=3)
        action.finish_step()
        self.person.stop_resting()
        action.finish_step()
        self.assertFalse(action.on_break)
        self.assertEqual(self.person.actions.current, action)

    def test_falling_asleep_ends_the_work(self):
        self.person.tiredness.value = 20
        action = self.person.actions.start(Chop, goal=3)
        action.finish_step()
        self.person.sleep.value = 20
        self.person.fall_asleep()
        self.assertIsNone(self.person.actions.current)


class Whittle(Action):
    """One round a minute; the rounds in `spoiled` come to nothing."""

    noun = "whittling"
    made = AttributeProperty(default=0)
    rounds = AttributeProperty(default=0)
    spoiled = AttributeProperty(default=())
    enough = AttributeProperty(default=None)

    def at_begin(self):
        return 600

    def at_step(self):
        self.rounds += 1
        if self.rounds in self.spoiled:
            raise RoundFailed("The stick snaps.")
        self.made += 1
        return None

    def wants_more(self):
        return self.enough is None or self.made < self.enough


class TestStints(EvenniaTest):
    """Any action can be kept up for a while, round after round."""

    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="worker", location=self.room1)
        self.person.stop_metabolism()
        clock = patch("world.gameclock.now_seconds", return_value=0.0)
        self.now = clock.start()
        self.addCleanup(clock.stop)

    def round(self, action):
        self.now.return_value += 600
        action.finish_step()

    def test_without_a_time_one_round_is_all(self):
        action = self.person.actions.start(Whittle)
        self.round(action)
        self.assertIsNone(self.person.actions.current)

    def test_round_after_round_until_the_time_is_up(self):
        action = self.person.actions.start(Whittle, until=1800.0, spoiled=(2,))
        with patch.object(self.person, "msg") as msg:
            self.round(action)
            self.round(action)
        self.assertIn("The stick snaps.", [call.args[0] for call in msg.call_args_list if call.args])
        self.assertEqual(self.person.actions.current, action)
        with patch.object(self.room1, "msg_contents") as told:
            self.round(action)
        self.assertIsNone(self.person.actions.current)
        self.assertIn("$You() $conj(finish) whittling.", [call.args[0] for call in told.call_args_list])

    def test_stops_early_when_it_wants_no_more(self):
        action = self.person.actions.start(Whittle, until=36000.0, enough=1)
        self.round(action)
        self.assertIsNone(self.person.actions.current)

    def test_less_time_than_one_round_is_refused(self):
        with self.assertRaisesRegex(ActionFailed, "That alone takes about 10 minutes."):
            self.person.actions.start(Whittle, until=120.0)
        self.assertIsNone(self.person.actions.current)

    def test_a_spoiled_round_alone_just_fails(self):
        action = self.person.actions.start(Whittle, spoiled=(1,))
        self.round(action)
        self.assertIsNone(self.person.actions.current)


class TestSleepingDuringWork(EvenniaTest):
    """Drowsy at night, a creature sleeps and goes on in the morning."""

    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="worker", location=self.room1)
        self.person.stop_metabolism()
        night = patch("world.living.metabolism.is_night", return_value=True)
        self.night = night.start()
        self.addCleanup(night.stop)

    def test_sleeps_and_goes_back_to_work(self):
        self.person.sleep.value = 17
        action = self.person.actions.start(Count, goal=3)
        action.finish_step()
        self.assertTrue(self.person.is_asleep)
        self.assertEqual(self.person.actions.current, action)
        self.assertIn("Sleeping", action.prompt_label())
        action.finish_step()
        self.assertTrue(action.on_break)
        self.person.sleep.value = 0
        self.person.wake()
        action.finish_step()
        self.assertFalse(action.on_break)
        self.assertFalse(self.person.is_resting)
        action.finish_step()
        self.assertEqual(action.reached, 2)

    def test_by_day_only_when_really_sleepy(self):
        self.night.return_value = False
        self.person.sleep.value = 17
        action = self.person.actions.start(Count, goal=3)
        action.finish_step()
        self.assertFalse(self.person.is_asleep)
        self.person.sleep.value = 25
        action.finish_step()
        self.assertTrue(self.person.is_asleep)

    def test_waking_yourself_goes_back_to_work(self):
        self.person.sleep.value = 17
        action = self.person.actions.start(Count, goal=3)
        action.finish_step()
        self.person.stop_resting()
        action.finish_step()
        self.assertFalse(action.on_break)


class TestTakingUpWorkAgain(EvenniaTest):
    def test_a_plan_starts_the_same_work(self):
        person = create_object("world.living.people.Person", key="worker", location=self.room1)
        person.stop_metabolism()
        action = person.actions.start(Whittle, until=gameclock.now_seconds() + 36000)
        plan = action.plan()
        action.interrupt()
        person.actions.resume(plan)
        self.assertIsInstance(person.actions.current, Whittle)
        self.assertEqual(person.actions.current.until, plan["attributes"]["until"])


class TestExertion(EvenniaTest):
    """Food, water and body heat follow how hard the work is."""

    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="worker", location=self.room1)
        self.person.stop_metabolism()

    def thirst_in_an_hour(self):
        before = self.person.thirst.value
        self.person.thirst.tick(1)
        return self.person.thirst.value - before

    def test_harder_work_burns_more(self):
        at_ease = self.thirst_in_an_hour()
        action = self.person.actions.start(Whittle)
        with patch.object(Whittle, "exertion", 0.5):
            light = self.thirst_in_an_hour()
            warmth = self.person.thermal.heat_production
        with patch.object(Whittle, "exertion", 1.5):
            heavy = self.thirst_in_an_hour()
            self.assertGreater(self.person.thermal.heat_production, warmth)
        self.assertLess(at_ease, light)
        self.assertLess(light, heavy)
        action.on_break = True
        self.assertEqual(self.thirst_in_an_hour(), at_ease)

    def test_walking_over_hard_ground_and_under_a_load(self):
        there = create_object("typeclasses.rooms.Room", key="hill")
        way = create_object("typeclasses.exits.Exit", key="up", location=self.room1, destination=there)
        way.travel_minutes, way.tiredness_cost = 60, 6
        walk = self.person.actions.start(Walk, exit_id=way.id)
        self.assertAlmostEqual(self.person.exertion, 1.0)
        way.tiredness_cost = 12
        self.assertAlmostEqual(walk.exertion, 2.0)
        create_object("typeclasses.objects.Item", key="rock", location=self.person).weight.value = 5000
        self.assertGreater(walk.exertion, 2.0)
