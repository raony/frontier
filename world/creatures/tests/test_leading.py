"""Tests for leading animals."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest


class TestLeading(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="person", location=self.room1)
        self.dog = create_object("world.creatures.animals.Dog", key="dog", location=self.room1)
        self.exit = create_object("typeclasses.exits.EasyExit", key="east", location=self.room1, destination=self.room2)

    def test_led_animal_follows_through_the_exit(self):
        self.dog.led_by_id = self.person.id
        self.exit.at_traverse(self.person, self.room2)
        self.assertEqual(self.dog.location, self.room2)
        self.assertEqual(self.dog.leader, self.person)

    def test_following_tires_the_animal(self):
        self.dog.led_by_id = self.person.id
        before = self.dog.tiredness.value
        self.exit.at_traverse(self.person, self.room2)
        self.assertGreater(self.dog.tiredness.value, before)

    def test_unled_animal_stays(self):
        self.exit.at_traverse(self.person, self.room2)
        self.assertEqual(self.dog.location, self.room1)

    def test_teleporting_leader_leaves_the_animal_behind(self):
        self.dog.led_by_id = self.person.id
        self.person.move_to(self.room2, quiet=True)
        self.assertEqual(self.dog.location, self.room1)
        self.assertIsNone(self.dog.leader)

    def test_display_state(self):
        self.dog.led_by_id = self.person.id
        self.assertIn("(led by you)", self.dog.get_display_name(self.person))
        self.assertIn("(led by person)", self.dog.get_display_name(self.char1))
