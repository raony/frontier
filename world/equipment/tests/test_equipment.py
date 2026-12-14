"""Tests for wearing items on body wear slots."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.equipment import AlreadyEquippedError, CannotWearError, MissingBodyPartError


class EquipmentTestCase(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.wearer = create_object("world.living.people.Person", key="Wearer", location=self.room1)

    def item(self, typeclass, key):
        return create_object(f"typeclasses.objects.{typeclass}", key=key, location=self.wearer)


class TestEquipmentHandler(EquipmentTestCase):
    def test_wear_slots_come_from_body(self):
        self.assertIn("head", self.wearer.equipment.slots)
        self.assertIn("left foot", self.wearer.equipment.slots)

    def test_wear_hat(self):
        hat = self.item("HeadItem", "hat")
        self.assertTrue(self.wearer.equipment.add(hat))
        self.assertEqual(self.wearer.equipment.all, [hat])
        self.assertEqual(self.wearer.equipment.get_slots_for(hat), ["head"])
        self.assertIn("(head)", hat.get_display_name(self.wearer))

    def test_boots_cover_both_feet(self):
        boots = self.item("FeetItem", "boots")
        self.wearer.equipment.add(boots)
        self.assertCountEqual(self.wearer.equipment.get_slots_for(boots), ["left foot", "right foot"])

    def test_occupied_slot(self):
        self.wearer.equipment.add(self.item("HeadItem", "hat"))
        with self.assertRaises(AlreadyEquippedError) as caught:
            self.wearer.equipment.add(self.item("HeadItem", "helmet"))
        self.assertEqual(caught.exception.worn.key, "hat")

    def test_not_wearable(self):
        with self.assertRaises(CannotWearError):
            self.wearer.equipment.add(self.item("Item", "stick"))

    def test_unknown_wear_location(self):
        tail_ring = self.item("WearableItem", "tail ring")
        tail_ring.wear_location = "tail"
        with self.assertRaises(CannotWearError):
            self.wearer.equipment.add(tail_ring)

    def test_wearing_releases_held_item(self):
        hat = self.item("HeadItem", "hat")
        self.wearer.held_items.add(hat, ["right hand"])
        self.wearer.equipment.add(hat)
        self.assertEqual(self.wearer.held_items.all, [])

    def test_remove(self):
        hat = self.item("HeadItem", "hat")
        self.wearer.equipment.add(hat)
        self.assertTrue(self.wearer.equipment.remove(hat))
        self.assertFalse(self.wearer.equipment.remove(hat))


class TestLosingWornParts(EquipmentTestCase):
    def test_boots_come_off_when_a_foot_is_lost(self):
        boots = self.item("FeetItem", "boots")
        self.wearer.equipment.add(boots)
        self.wearer.body.lose("left foot")
        self.assertEqual(self.wearer.equipment.all, [])
        self.assertEqual(boots.location, self.wearer)

    def test_cannot_wear_boots_without_a_foot(self):
        self.wearer.body.lose("left leg")
        with self.assertRaises(MissingBodyPartError):
            self.wearer.equipment.add(self.item("FeetItem", "boots"))

    def test_hat_stays_when_a_foot_is_lost(self):
        hat = self.item("HeadItem", "hat")
        self.wearer.equipment.add(hat)
        self.wearer.body.lose("left foot")
        self.assertEqual(self.wearer.equipment.all, [hat])
