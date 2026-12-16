"""Tests for animals acting on their own."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest


class TestBehaviour(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="person", location=self.room1)
        self.dog = create_object("world.creatures.animals.Dog", key="dog", location=self.room1)
        self.exit = create_object("typeclasses.exits.EasyExit", key="east", location=self.room1, destination=self.room2)

    def feed(self):
        meat = create_object("typeclasses.objects.Food", key="meat", location=self.room1)
        meat.move_to(self.dog, quiet=True, move_type="give")
        with patch("world.creatures.behavior.delay", lambda _t, func, *args: func(*args)):
            meat.at_give(self.person, self.dog)
        return meat

    def test_dog_wanders_with_a_script(self):
        self.assertTrue(self.dog.scripts.get("wander"))

    def test_fed_dog_eats_and_bonds(self):
        self.dog.hunger.value = 500
        self.feed()
        self.assertEqual(self.dog.owner_id, self.person.id)
        self.assertGreater(self.dog.hunger.gut, 0)
        self.assertLess(self.dog.hunger.felt, 500)
        self.assertEqual(self.dog.held_items.all, [])

    def test_dog_follows_its_owner(self):
        self.feed()
        self.exit.at_traverse(self.person, self.room2)
        self.assertEqual(self.dog.location, self.room2)

    def test_unminded_dog_wanders_off(self):
        self.assertTrue(self.dog.wander())
        self.assertEqual(self.dog.location, self.room2)

    def test_dog_stays_with_its_owner(self):
        self.feed()
        self.assertFalse(self.dog.wander())

    def test_led_horse_does_not_wander(self):
        horse = create_object("world.creatures.animals.Horse", key="horse", location=self.room1)
        horse.led_by_id = self.person.id
        self.assertFalse(horse.wander())
        self.assertEqual(horse.location, self.room1)

    def test_horse_does_not_follow_its_owner_unled(self):
        horse = create_object("world.creatures.animals.Horse", key="horse", location=self.room1)
        horse.owner_id = self.person.id
        self.exit.at_traverse(self.person, self.room2)
        self.assertEqual(horse.location, self.room1)


class TestFetch(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.person = create_object("world.living.people.Person", key="person", location=self.room1)
        self.dog = create_object("world.creatures.animals.Dog", key="dog", location=self.room1)
        self.dog.owner_id = self.person.id
        self.east = create_object("typeclasses.exits.EasyExit", key="east", location=self.room1, destination=self.room2)
        self.west = create_object("typeclasses.exits.EasyExit", key="west", location=self.room2, destination=self.room1)
        self.stick = create_object("typeclasses.objects.Item", key="stick", location=self.room1)

    def immediate(self):
        return patch("world.creatures.behavior.delay", lambda _t, func, *args: func(*args))

    def test_fetches_through_an_exit_and_drops_it_at_the_owners_feet(self):
        self.stick.move_to(self.room2, quiet=True)
        with self.immediate():
            self.dog.at_thrown_nearby(self.stick, self.person, self.east)
        self.assertEqual(self.dog.location, self.room1)
        self.assertEqual(self.stick.location, self.room1)

    def test_ignores_strangers(self):
        stranger = create_object("world.living.people.Person", key="stranger", location=self.room1)
        self.stick.move_to(self.room2, quiet=True)
        with self.immediate():
            self.dog.at_thrown_nearby(self.stick, stranger, self.east)
        self.assertEqual(self.dog.location, self.room1)
        self.assertEqual(self.stick.location, self.room2)

    def test_horses_do_not_fetch(self):
        horse = create_object("world.creatures.animals.Horse", key="horse", location=self.room1)
        horse.owner_id = self.person.id
        self.stick.move_to(self.room2, quiet=True)
        with self.immediate():
            horse.at_thrown_nearby(self.stick, self.person, self.east)
        self.assertEqual(horse.location, self.room1)
