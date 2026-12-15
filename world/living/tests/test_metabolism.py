"""
Tests for the metabolism system.
"""
import unittest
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
    """Test suite for HungerManager class."""

    def setUp(self):
        super().setUp()
        self.hunger = HungerManager(self.char1)

    def test_hunger_manager_initialization(self):
        """Test HungerManager initialization."""
        self.assertIsInstance(self.hunger, HungerManager)
        self.assertEqual(self.hunger.attribute, 'hunger')
        self.assertEqual(self.hunger.increase_modifier, 0.3)

    def test_hunger_messages(self):
        """Test hunger messages."""
        self.assertEqual(self.hunger.messages[0], "")
        self.assertEqual(self.hunger.messages[1], "You feel hungry.")
        self.assertEqual(self.hunger.messages[2], "You're starving.")
        self.assertEqual(self.hunger.messages[3], "You're gonna die.")

    def test_hunger_labels(self):
        """Test hunger labels."""
        self.assertEqual(self.hunger.labels[0], "sated")
        self.assertEqual(self.hunger.labels[1], "hungry")
        self.assertEqual(self.hunger.labels[2], "starving")
        self.assertEqual(self.hunger.labels[3], "starving to death")

    def test_hunger_status(self):
        """Test hunger status based on level."""
        self.assertIsNone(self.hunger.status())  # Level 0 returns None

        self.hunger.value = 15
        self.assertEqual(self.hunger.status(), "hungry")

        self.hunger.value = 45
        self.assertEqual(self.hunger.status(), "starving")

        self.hunger.value = 80
        self.assertEqual(self.hunger.status(), "starving to death")


class TestThirstManager(EvenniaTest):
    """Test suite for ThirstManager class."""

    def setUp(self):
        super().setUp()
        self.thirst = ThirstManager(self.char1)

    def test_thirst_manager_initialization(self):
        """Test ThirstManager initialization."""
        self.assertIsInstance(self.thirst, ThirstManager)
        self.assertEqual(self.thirst.attribute, 'thirst')
        self.assertEqual(self.thirst.increase_modifier, 1.4)

    def test_thirst_messages(self):
        """Test thirst messages."""
        self.assertEqual(self.thirst.messages[1], "You feel thirsty.")
        self.assertEqual(self.thirst.messages[2], "You're starving for water.")
        self.assertEqual(self.thirst.messages[3], "You're gonna die of thirst.")

    def test_thirst_labels(self):
        """Test thirst labels."""
        self.assertEqual(self.thirst.labels[0], "quenched")
        self.assertEqual(self.thirst.labels[1], "thirsty")
        self.assertEqual(self.thirst.labels[2], "parched")
        self.assertEqual(self.thirst.labels[3], "dying of thirst")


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
        self.assertEqual(len(handlers), 3)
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
        self.living_obj.metabolism_tick(1)
        self.assertAlmostEqual(self.living_obj.thirst.value, 2.8)
        self.assertAlmostEqual(self.living_obj.hunger.value, 0.6)

    def test_tick_scales_needs_by_elapsed_hours(self):
        self.living_obj.metabolism_tick(0.5)
        self.assertAlmostEqual(self.living_obj.thirst.value, 1.4 * 0.5)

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
        # Test eating
        self.living_obj.hunger.value = 50
        self.living_obj.eat(None, 20)
        self.assertEqual(self.living_obj.hunger.value, 30)

        # Test drinking
        water = create_object("world.physical.liquid.Water", key="Water")
        water.weight.value = 100  # 2 hydration points
        self.living_obj.thirst.value = 50
        self.living_obj.drink(water)
        self.assertEqual(self.living_obj.thirst.value, 48)

    def test_update_living_status(self):
        """Test update living status triggers death."""
        # Ensure object has a location
        self.living_obj.move_to(self.room1)

        # Set hunger to lethal level
        self.living_obj.hunger.value = 100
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
        self.assertEqual(self.person.tiredness.value, 19.5)

    def test_resting_recovers_faster(self):
        self.person.tiredness.value = 20
        self.person.start_resting()
        self.person.tiredness.tick()
        self.assertEqual(self.person.tiredness.value, 16)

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
