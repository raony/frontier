"""Tests for holding items with grasping body parts."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest


class HoldingTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.holder = create_object("world.living.people.Person", key="Holder", location=self.room1)
        self.holder.holding_strength = 1000
        self.stick = self.item("stick", 500)

    def item(self, key, weight=100):
        item = create_object("typeclasses.objects.Item", key=key, location=self.holder)
        item.weight.value = weight
        return item


class TestHoldableDisplay(HoldingTestCase):
    def test_holdable_tag(self):
        self.assertTrue(self.stick.tags.has("holdable", category="holding"))

    def test_weight_indicator_relative_to_strength(self):
        self.assertIn("░", self.stick.get_display_name(self.holder))
        self.stick.weight.value = 2000
        self.assertIn("▒", self.stick.get_display_name(self.holder))
        self.stick.weight.value = 5000
        self.assertIn("█", self.stick.get_display_name(self.holder))

    def test_no_weight_indicator_for_lookers_without_hands(self):
        rock = create_object("typeclasses.objects.Object", key="rock")
        self.assertNotIn("░", self.stick.get_display_name(rock))

    def test_command_narration_hides_weight_and_grip(self):
        self.holder.held_items.add(self.stick, ["right hand"])
        name = self.stick.get_display_name(self.holder, command_narration=True)
        self.assertNotIn("░", name)
        self.assertNotIn("right hand", name)

    def test_held_item_shows_grip(self):
        self.holder.held_items.add(self.stick, ["right hand"])
        self.assertIn("(right hand)", self.stick.get_display_name(self.holder))


class TestHeldItemsHandler(HoldingTestCase):
    def test_slots_come_from_grasping_parts_dominant_first(self):
        self.assertEqual(self.holder.held_items.slots, ["right hand", "left hand"])
        self.holder.dominant_grasp = "left hand"
        self.assertEqual(self.holder.held_items.slots, ["left hand", "right hand"])

    def test_resolve_slot_shortcuts(self):
        held = self.holder.held_items
        self.assertEqual(held.resolve_slot("main"), ["right hand"])
        self.assertEqual(held.resolve_slot("off"), ["left hand"])
        self.assertEqual(held.resolve_slot("left"), ["left hand"])
        self.assertEqual(held.resolve_slot("both"), ["right hand", "left hand"])
        self.assertEqual(held.resolve_slot("tail"), [])

    def test_add_and_remove(self):
        held = self.holder.held_items
        self.assertTrue(held.add(self.stick, ["right hand"]))
        self.assertEqual(held.all, [self.stick])
        self.assertEqual(held.available_slots, ["left hand"])
        self.assertTrue(held.remove(self.stick))
        self.assertEqual(held.all, [])

    def test_cannot_hold_too_heavy_item_with_one_hand(self):
        log = self.item("log", 1500)
        self.assertFalse(self.holder.held_items.add(log, ["right hand"]))
        self.assertTrue(self.holder.held_items.add(log, ["right hand", "left hand"]))
        self.assertEqual(self.holder.held_items.describe(log), "both hands")

    def test_cannot_use_occupied_hand(self):
        stone = self.item("stone")
        self.holder.held_items.add(self.stick, ["right hand"])
        self.assertFalse(self.holder.held_items.add(stone, ["right hand"]))

    def test_dropping_releases_item(self):
        self.holder.held_items.add(self.stick, ["right hand"])
        self.stick.move_to(self.room1, quiet=True)
        self.assertFalse(self.stick.tags.has("held", category="holding"))


class TestLosingHands(HoldingTestCase):
    def test_losing_a_hand_removes_the_slot(self):
        self.holder.body.lose("left hand")
        self.assertEqual(self.holder.held_items.slots, ["right hand"])

    def test_item_in_lost_hand_falls(self):
        self.holder.held_items.add(self.stick, ["left hand"])
        self.holder.body.lose("left arm")
        self.assertEqual(self.stick.location, self.room1)
        self.assertFalse(self.stick.tags.has("held", category="holding"))

    def test_item_in_other_hand_stays(self):
        self.holder.held_items.add(self.stick, ["right hand"])
        self.holder.body.lose("left hand")
        self.assertEqual(self.holder.held_items.all, [self.stick])

    def test_two_handed_item_falls_when_one_hand_is_lost(self):
        log = self.item("log", 1500)
        self.holder.held_items.add(log, ["right hand", "left hand"])
        self.holder.body.lose("right hand")
        self.assertEqual(log.location, self.room1)
