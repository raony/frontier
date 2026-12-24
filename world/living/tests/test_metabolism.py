"""
Tests for the metabolism system.
"""
import unittest
from unittest.mock import patch
from evennia.utils.test_resources import EvenniaTest
from evennia import create_object
from world.living.metabolism import MetabolismHandler, HungerManager, ThirstManager, TirednessManager, MetabolismMixin


class TestMetabolismHandler(EvenniaTest):
    """Test suite for MetabolismHandler class."""

    def setUp(self):
        super().setUp()
        self.metabolism = MetabolismHandler(self.char1, 'test_attr')

    def test_metabolism_handler_initialization(self):
        """Test MetabolismHandler initialization."""
        self.assertIsNotNone(self.metabolism)
        self.assertEqual(self.metabolism.obj, self.char1)
        self.assertEqual(self.metabolism.attribute, 'test_attr')

    def test_metabolism_value_default(self):
        """Test default metabolism value."""
        self.assertEqual(self.metabolism.value, 0.0)

    def test_metabolism_value_setter(self):
        """Test setting metabolism value."""
        self.metabolism.value = 50.0
        self.assertEqual(self.metabolism.value, 50.0)

    def test_metabolism_value_bounds(self):
        """Test metabolism value bounds (0-100)."""
        # Test below 0
        self.metabolism.value = -10
        self.assertEqual(self.metabolism.value, 0)

        # Test above 100
        self.metabolism.value = 150
        self.assertEqual(self.metabolism.value, 100)

    def test_metabolism_level_calculation(self):
        """Test metabolism level calculation based on thresholds."""
        # Default thresholds: [7, 30, 60]
        self.assertEqual(self.metabolism.level, 0)  # 0 value

        self.metabolism.value = 5
        self.assertEqual(self.metabolism.level, 0)  # Below first threshold

        self.metabolism.value = 15
        self.assertEqual(self.metabolism.level, 1)  # Above first threshold

        self.metabolism.value = 45
        self.assertEqual(self.metabolism.level, 2)  # Above second threshold

        self.metabolism.value = 80
        self.assertEqual(self.metabolism.level, 3)  # Above third threshold

    def test_metabolism_increase_decrease(self):
        """Test metabolism increase and decrease."""
        self.metabolism.increase(10)
        self.assertEqual(self.metabolism.value, 10)

        self.metabolism.decrease(5)
        self.assertEqual(self.metabolism.value, 5)

    def test_metabolism_reset(self):
        """Test metabolism reset."""
        self.metabolism.value = 50
        self.metabolism.reset()
        self.assertEqual(self.metabolism.value, 0)

    def test_metabolism_persistence(self):
        """Test metabolism value persists through attribute system."""
        self.metabolism.value = 25
        # Create new handler to test persistence
        new_metabolism = MetabolismHandler(self.char1, 'test_attr')
        self.assertEqual(new_metabolism.value, 25)


class TestHungerManager(EvenniaTest):
    """Kilocalories short, with food waiting in the stomach."""

    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="eater", location=self.room1)
        self.person.stop_metabolism()
        self.hunger = self.person.hunger

    def test_about_two_thousand_kcal_a_day_at_rest(self):
        self.assertEqual(self.hunger.attribute, "hunger")
        self.assertAlmostEqual(self.hunger.increase_modifier * 24, 2040)
        self.assertEqual(self.hunger.maximum, 90000)

    def test_labels_by_how_hungry_you_feel(self):
        self.assertEqual(self.hunger.label, "sated")
        self.assertIsNone(self.hunger.status())
        self.hunger.value = 400
        self.assertEqual(self.hunger.status(), "hungry")
        self.hunger.value = 2000
        self.assertEqual(self.hunger.status(), "very hungry")
        self.hunger.value = 5000
        self.assertEqual(self.hunger.status(), "starving")

    def test_a_meal_eases_hunger_at_once_and_feeds_the_body_over_hours(self):
        self.hunger.value = 800
        self.hunger.take_in(500)
        self.assertEqual(self.hunger.value, 800)
        self.assertEqual(self.hunger.label, "sated")
        self.hunger.digest(0.5)
        self.assertEqual(self.hunger.gut, 250)
        self.assertEqual(self.hunger.value, 550)

    def test_a_proper_meal_stills_hunger_however_starved(self):
        self.hunger.value = 7000
        self.hunger.take_in(190)
        self.assertEqual(self.hunger.label, "starving")
        self.hunger.take_in(1000)
        self.assertEqual(self.hunger.felt, 0)
        self.assertEqual(self.hunger.label, "sated")
        self.assertEqual(self.person.health.stage_of("starvation"), 0)

    def test_a_full_stomach_takes_no_more(self):
        self.hunger.value = 5000
        self.assertEqual(self.hunger.take_in(3000), 2500)
        self.assertEqual(self.hunger.room, 0)

    def test_work_burns_more(self):
        self.hunger.tick(1)
        at_rest = self.hunger.value
        self.hunger.value = 0
        self.person.attributes.add("moved_since_tick", True, category="metabolism")
        self.hunger.tick(1)
        self.assertAlmostEqual(self.hunger.value, at_rest + 4.5 * 60)

    def test_starvation_weakens_by_stages(self):
        self.hunger.value = 3000
        self.assertEqual(self.person.health.stage_of("starvation"), 0)
        self.assertTrue(self.person.abilities.weakened("strength"))
        self.hunger.value = 16000
        self.assertEqual(self.person.health.stage_of("starvation"), 1)
        self.hunger.value = 100
        self.assertFalse(self.person.health.has("starvation"))


class TestThirstManager(EvenniaTest):
    """Grams of water short, absorbed from the gut under a litre an hour."""

    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="drinker", location=self.room1)
        self.person.stop_metabolism()
        self.thirst = self.person.thirst

    def test_about_two_litres_a_day_at_rest(self):
        self.assertEqual(self.thirst.attribute, "thirst")
        self.assertAlmostEqual(self.thirst.increase_modifier * 24, 1920)
        self.assertAlmostEqual(self.thirst.maximum, 9000)

    def test_felt_past_one_percent_of_body_weight(self):
        self.thirst.value = 500
        self.assertEqual(self.thirst.label, "quenched")
        self.thirst.value = 700
        self.assertEqual(self.thirst.label, "thirsty")
        self.thirst.value = 2000
        self.assertEqual(self.thirst.label, "very thirsty")
        self.thirst.value = 4000
        self.assertEqual(self.thirst.label, "desperately thirsty")

    def test_a_drink_eases_thirst_before_the_body_catches_up(self):
        self.thirst.value = 3000
        self.thirst.take_in(1000)
        self.assertEqual(self.thirst.label, "quenched")
        self.assertEqual(self.thirst.wanted, 2000)
        self.thirst.digest(1)
        self.assertEqual(self.thirst.value, 2200)
        self.assertEqual(self.thirst.gut, 200)
        self.assertEqual(self.thirst.label, "thirsty")

    def test_thirst_is_a_feeling_the_body_can_be_dry_while_quenched(self):
        self.thirst.value = 6600
        self.thirst.take_in(1200)
        self.assertEqual(self.thirst.label, "quenched")
        self.assertEqual(self.person.health.stage_of("dehydration"), 2)
        self.thirst.digest(0.5)
        self.assertEqual(self.thirst.label, "quenched")
        self.thirst.digest(0.5)
        self.assertNotEqual(self.thirst.label, "quenched")

    def test_dehydration_weakens_knocks_out_and_kills(self):
        self.thirst.value = 1300
        self.assertEqual(self.person.health.stage_of("dehydration"), 0)
        self.assertTrue(self.person.abilities.weakened("endurance"))
        self.thirst.value = 3100
        self.assertEqual(self.person.health.stage_of("dehydration"), 1)
        self.thirst.value = 7900
        self.assertTrue(self.person.is_unconscious)
        self.thirst.value = 9000
        self.assertTrue(self.person.is_dead)


class TestTirednessManager(EvenniaTest):
    """Test suite for TirednessManager class."""

    def setUp(self):
        super().setUp()
        self.tiredness = TirednessManager(self.char1)

    def test_tiredness_manager_initialization(self):
        """Test TirednessManager initialization."""
        self.assertIsInstance(self.tiredness, TirednessManager)
        self.assertEqual(self.tiredness.attribute, 'tiredness')
        self.assertEqual(self.tiredness.increase_modifier, 1.0)

    def test_more_bands_so_rest_shows(self):
        self.assertEqual(
            [self.tiredness.labels[level] for level in range(6)],
            ["fresh", "a bit tired", "tired", "very tired", "exhausted", "about to collapse"],
        )
        self.tiredness.value = 26
        self.assertEqual(self.tiredness.label, "tired")
        self.tiredness.value = 12
        self.assertEqual(self.tiredness.label, "a bit tired")

    def test_tiredness_tick_resting(self):
        """Test tiredness tick when resting."""
        self.tiredness.value = 50
        self.char1.start_resting()

        self.tiredness.tick()
        # Should decrease when resting
        self.assertLess(self.tiredness.value, 50)

    def test_tiredness_tick_not_resting(self):
        """Moving since the last tick keeps tiring."""
        initial_value = self.tiredness.value
        self.char1.attributes.add("moved_since_tick", True, category="metabolism")
        self.tiredness.tick()
        # Should increase when not resting
        self.assertGreater(self.tiredness.value, initial_value)


class TestMetabolismMixin(EvenniaTest):
    """Test suite for MetabolismMixin class."""

    def setUp(self):
        super().setUp()
        # Create a test object with MetabolismMixin
        self.living_obj = create_object("world.living.people.Person", key="TestLiving")

    def test_metabolism_mixin_initialization(self):
        """Test MetabolismMixin initialization."""
        self.assertTrue(hasattr(self.living_obj, 'hunger'))
        self.assertTrue(hasattr(self.living_obj, 'thirst'))
        self.assertTrue(hasattr(self.living_obj, 'tiredness'))
        self.assertEqual(self.living_obj.metabolism, 1.0)

    def test_metabolism_handlers(self):
        """Test metabolism handlers list."""
        handlers = self.living_obj.metabolism_handlers
        self.assertEqual(len(handlers), 4)
        self.assertIn(self.living_obj.sleep, handlers)
        self.assertIn(self.living_obj.hunger, handlers)
        self.assertIn(self.living_obj.thirst, handlers)
        self.assertIn(self.living_obj.tiredness, handlers)

    def test_resting_state(self):
        """Test resting state management."""
        self.assertFalse(self.living_obj.is_resting)

        self.living_obj.start_resting()
        self.assertTrue(self.living_obj.is_resting)

        self.living_obj.stop_resting()
        self.assertFalse(self.living_obj.is_resting)

    def test_metabolism_interval(self):
        """Ten game minutes between ticks (100 real seconds at 6x), whatever the metabolism."""
        self.assertEqual(self.living_obj.metabolism_interval, 100)

        self.living_obj.metabolism = 2.0
        self.assertEqual(self.living_obj.metabolism_interval, 100)

    def test_faster_metabolism_burns_food_and_water_faster(self):
        self.living_obj.metabolism = 2.0
        with patch.object(type(self.living_obj.thermal), "felt_air", self.living_obj.thermal.comfort):
            self.living_obj.metabolism_tick(1)
        self.assertAlmostEqual(self.living_obj.thirst.value, 160)
        self.assertAlmostEqual(self.living_obj.hunger.value, 170)

    def test_tick_scales_needs_by_elapsed_hours(self):
        self.living_obj.metabolism_tick(0.5)
        self.assertAlmostEqual(self.living_obj.thirst.value, 40)
        self.assertAlmostEqual(self.living_obj.sleep.value, 0.5)

    def test_reset_survival_stats(self):
        """Test reset survival stats."""
        # Set some values
        self.living_obj.hunger.value = 50
        self.living_obj.thirst.value = 30
        self.living_obj.tiredness.value = 40
        self.living_obj.start_resting()

        # Reset
        self.living_obj.reset_survival_stats()

        # Check all reset
        self.assertEqual(self.living_obj.hunger.value, 0)
        self.assertEqual(self.living_obj.thirst.value, 0)
        self.assertEqual(self.living_obj.tiredness.value, 0)
        self.assertFalse(self.living_obj.is_resting)

    def test_eat_drink(self):
        """Test eat and drink functionality."""
        self.living_obj.hunger.value = 500
        self.living_obj.eat(None, 200)
        self.assertEqual(self.living_obj.hunger.gut, 200)

        water = create_object("world.physical.liquid.Water", key="Water")
        water.weight.value = 100
        self.living_obj.thirst.value = 500
        self.living_obj.drink(water)
        self.assertEqual(self.living_obj.thirst.gut, 100)
        self.assertFalse(water.pk)

    def test_update_living_status(self):
        """Test update living status triggers death."""
        # Ensure object has a location
        self.living_obj.move_to(self.room1)

        self.living_obj.hunger.value = self.living_obj.hunger.maximum
        self.living_obj.update_living_status()

        # Should be dead
        self.assertTrue(self.living_obj.is_dead)


class TestExhaustion(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="person", location=self.room1)

    def test_standing_still_recovers_slowly(self):
        self.person.tiredness.value = 20
        self.person.tiredness.tick()
        self.assertEqual(self.person.tiredness.value, 17)

    def test_resting_recovers_faster(self):
        self.person.tiredness.value = 20
        self.person.start_resting()
        self.person.tiredness.tick()
        self.assertEqual(self.person.tiredness.value, 8)

    def test_a_long_walk_wears_you_down(self):
        self.person.tiredness.value = 50
        self.assertEqual(self.person.health.stage_of("exhaustion"), 0)
        self.assertLess(self.person.endurance, 1.0)
        self.person.tiredness.value = 10
        self.assertFalse(self.person.health.has("exhaustion"))

    def test_exhaustion_knocks_out_instead_of_killing(self):
        self.person.tiredness.value = 100
        self.assertFalse(self.person.is_dead)
        self.assertTrue(self.person.is_unconscious)
        self.assertTrue(self.person.is_resting)

    def test_wakes_up_once_recovered(self):
        self.person.tiredness.value = 100
        for _ in range(10):
            self.person.tiredness.tick()
        self.assertFalse(self.person.is_unconscious)
        self.assertLess(self.person.tiredness.value, 50)

    def test_unconscious_cannot_walk(self):
        self.person.tiredness.value = 100
        self.assertFalse(self.person.move_to(self.room2, move_type="traverse"))

    def test_walking_while_resting_stands_up_first(self):
        self.person.start_resting()
        self.assertTrue(self.person.move_to(self.room2, move_type="traverse"))
        self.assertFalse(self.person.is_resting)


class TestSleep(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="sleeper", location=self.room1)
        self.person.stop_metabolism()
        self.sleep = self.person.sleep
        night = patch("world.living.metabolism.is_night", return_value=True)
        self.night = night.start()
        self.addCleanup(night.stop)

    def test_owed_an_hour_an_hour_awake_more_at_work(self):
        self.sleep.tick(2)
        self.assertEqual(self.sleep.value, 2)
        self.person.attributes.add("moved_since_tick", True, category="metabolism")
        self.sleep.tick(2)
        self.assertEqual(self.sleep.value, 5)

    def test_a_night_asleep_pays_back_a_day(self):
        self.sleep.value = 18
        self.person.fall_asleep()
        self.assertTrue(self.person.is_resting)
        for _ in range(7):
            self.sleep.tick(1)
        self.assertTrue(self.person.is_asleep)
        self.sleep.tick(1)
        self.assertEqual(self.sleep.value, 0)
        self.assertFalse(self.person.is_asleep)
        self.assertTrue(self.person.is_resting)

    def test_by_day_sleep_is_shallow_and_you_wake_early(self):
        self.night.return_value = False
        self.sleep.value = 18
        self.person.fall_asleep()
        for _ in range(6):
            self.sleep.tick(1)
        self.assertFalse(self.person.is_asleep)
        self.assertGreater(self.sleep.value, 0)

    def test_resting_does_not_pay_back_sleep(self):
        self.sleep.value = 10
        self.person.start_resting()
        self.sleep.tick(1)
        self.assertEqual(self.sleep.value, 11)

    def test_lack_of_sleep_dulls_the_senses(self):
        self.sleep.value = 30
        self.assertEqual(self.person.health.stage_of("sleep loss"), 0)
        self.assertLess(self.person.perception, 1.0)
        self.assertEqual(self.sleep.label, "sleepy")

    def test_kept_awake_too_long_you_fall_asleep_where_you_are(self):
        self.sleep.value = 72
        self.assertTrue(self.person.is_asleep)

    def test_standing_up_wakes_you(self):
        self.sleep.value = 20
        self.person.fall_asleep()
        self.person.stop_resting()
        self.assertFalse(self.person.is_asleep)
