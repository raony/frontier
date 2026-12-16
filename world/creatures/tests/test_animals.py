"""Tests for animal creature types."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.body import GRASP


class AnimalTestCase(EvenniaTest):
    def item(self, typeclass, key, weight=100, location=None):
        obj = create_object(f"typeclasses.objects.{typeclass}", key=key, location=location or self.room1)
        obj.weight.value = weight
        return obj


class TestDog(AnimalTestCase):
    def setUp(self):
        super().setUp()
        self.dog = create_object("world.creatures.animals.Dog", key="dog", location=self.room1)

    def test_body(self):
        self.assertEqual(self.dog.body.plan.key, "quadruped")
        self.assertEqual(self.dog.body.gait, "walk")
        self.assertEqual(self.dog.weight.value, 25000)
        self.assertEqual(self.dog.possessive_pronoun, "its")

    def test_carries_a_stick_in_its_mouth(self):
        stick = self.item("Item", "stick")
        stick.move_to(self.dog, quiet=True)
        self.assertEqual(self.dog.held_items.get_slots_for(stick), ["mouth"])

    def test_mouth_holds_one_thing(self):
        self.item("Item", "stick").move_to(self.dog, quiet=True)
        bone = self.item("Item", "bone")
        bone.move_to(self.dog, quiet=True)
        self.assertEqual(bone.location, self.room1)

    def test_too_heavy_for_its_jaws(self):
        log = self.item("Item", "log", weight=5000)
        log.move_to(self.dog, quiet=True)
        self.assertEqual(log.location, self.room1)

    def test_gets_hungry_faster_than_a_person(self):
        person = create_object("world.living.people.Person", key="person", location=self.room1)
        per_kg = lambda creature: creature.hunger.increase_modifier / creature.hunger.body_mass
        self.assertGreater(per_kg(self.dog), per_kg(person))


class TestHorse(AnimalTestCase):
    def setUp(self):
        super().setUp()
        self.horse = create_object("world.creatures.animals.Horse", key="horse", location=self.room1)

    def test_cannot_grasp(self):
        self.assertFalse(self.horse.body.can(GRASP))
        stick = self.item("Item", "stick")
        stick.move_to(self.horse, quiet=True)
        self.assertEqual(stick.location, self.room1)

    def test_wears_saddlebags_full_of_supplies(self):
        bags = self.item("Saddlebags", "saddlebags", weight=2000)
        bags.move_to(self.horse, quiet=True, move_type="wear")
        self.horse.equipment.add(bags)
        self.item("Item", "supplies", weight=30000, location=bags)
        self.assertEqual(self.horse.burden.label, "lightly burdened")

    def test_cannot_wear_a_hat(self):
        from world.equipment import CannotWearError

        hat = self.item("HeadItem", "hat")
        hat.move_to(self.horse, quiet=True, move_type="wear")
        with self.assertRaises(CannotWearError):
            self.horse.equipment.add(hat)
