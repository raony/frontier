"""Tests for the burden of carried weight."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest


class TestBurden(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.carrier = create_object("world.living.people.Person", key="Carrier", location=self.room1)
        self.carrier.carry_capacity = 10000
        self.carrier.holding_strength = 10000

    def thing(self, typeclass, key, weight):
        obj = create_object(f"typeclasses.objects.{typeclass}", key=key, location=self.room1)
        obj.weight.value = weight
        return obj

    def hold(self, key, weight):
        obj = self.thing("Item", key, weight)
        obj.move_to(self.carrier, quiet=True)
        return obj

    def wear_backpack(self, contents_weight):
        backpack = self.thing("Backpack", "backpack", 0)
        backpack.move_to(self.carrier, quiet=True, move_type="wear")
        self.carrier.equipment.add(backpack)
        self.thing("Item", "load", contents_weight).move_to(backpack, quiet=True)
        return backpack

    def test_unburdened(self):
        self.assertEqual(self.carrier.burden.load, 0)
        self.assertEqual(self.carrier.burden.label, "unburdened")
        self.assertEqual(self.carrier.movement_cost(10), 10)

    def test_held_weight_counts_double(self):
        self.hold("rock", 2000)
        self.assertEqual(self.carrier.burden.load, 4000)

    def test_worn_weight_counts_once_with_contents(self):
        self.wear_backpack(3000)
        self.assertEqual(self.carrier.burden.load, 3000)

    def test_carrying_in_a_backpack_is_cheaper_than_in_hand(self):
        self.wear_backpack(3000)
        packed = self.carrier.movement_cost(10)
        self.carrier.equipment.all[0].contents[0].move_to(self.carrier, quiet=True)
        self.assertGreater(self.carrier.movement_cost(10), packed)

    def test_labels(self):
        self.hold("rock", 2000)
        self.assertEqual(self.carrier.burden.label, "lightly burdened")
        self.hold("log", 4000)
        self.assertEqual(self.carrier.burden.label, "overloaded")

    def test_holding_weight_slows_recovery_while_standing(self):
        self.carrier.tiredness.value = 10
        self.carrier.tiredness.tick()
        empty_handed = self.carrier.tiredness.value
        self.hold("rock", 5000)
        self.carrier.tiredness.value = 10
        self.carrier.tiredness.tick()
        self.assertGreater(self.carrier.tiredness.value, empty_handed)
