"""Tests for exit traversal costs."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest


class TestExitTiredness(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.walker = create_object("typeclasses.characters.Character", key="Walker", location=self.room1)
        self.initial_tiredness = self.walker.tiredness.value

    def test_easy_exit_adds_tiredness(self):
        exit_obj = create_object("typeclasses.exits.EasyExit", key="east", location=self.room1, destination=self.room2)
        exit_obj.at_traverse(self.walker, self.room2)
        self.assertEqual(self.walker.tiredness.value - self.initial_tiredness, 10)
        self.assertEqual(self.walker.location, self.room2)

    def test_hard_exit_adds_more_tiredness(self):
        exit_obj = create_object("typeclasses.exits.HardExit", key="up", location=self.room1, destination=self.room2)
        exit_obj.at_traverse(self.walker, self.room2)
        self.assertEqual(self.walker.tiredness.value - self.initial_tiredness, 30)

    def test_free_exit_adds_no_tiredness(self):
        exit_obj = create_object("typeclasses.exits.Exit", key="north", location=self.room1, destination=self.room2)
        exit_obj.at_traverse(self.walker, self.room2)
        self.assertEqual(self.walker.tiredness.value, self.initial_tiredness)

    def test_objects_without_tiredness_can_traverse(self):
        exit_obj = create_object("typeclasses.exits.EasyExit", key="east", location=self.room1, destination=self.room2)
        exit_obj.at_traverse(self.obj1, self.room2)
        self.assertEqual(self.obj1.location, self.room2)
