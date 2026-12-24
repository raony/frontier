"""Animals crossing into other areas: fleeing game, wandering pets, slow companions."""

from unittest.mock import patch

from evennia import create_object

from world.actions import Walk
from world.creatures import wildlife
from world.creatures.animals import Dog
from world.equipment.commands.carry import CmdThrow
from world.geography.places import connect, ensure_area

from .test_hunting import HuntingTestCase


class TestGettingAway(HuntingTestCase):
    def next_area(self):
        there = ensure_area(self.plains.cell.neighbors()[0])
        return there, connect(self.plains, there)

    def test_game_runs_into_the_next_area_and_lingers(self):
        deer = wildlife.spawn(self.plains, "deer", self.char1, wary=False)
        deer.flee()
        with (
            patch("world.creatures.flee.random.random", return_value=0.0),
            patch.object(self.char1, "msg") as msg,
        ):
            deer.actions.current.finish_step()
        self.assertIn("The deer runs off to the ", str(msg.call_args_list))
        self.assertIsNotNone(deer.pk)
        self.assertNotEqual(deer.location, self.plains)
        self.assertIsNone(deer.actions.current)
        self.assertFalse(wildlife.fade_if_unseen(deer))
        deer.stay_until = 0
        self.assertTrue(wildlife.fade_if_unseen(deer))

    def test_a_wandering_dog_takes_its_time(self):
        there, way = self.next_area()
        dog = create_object(Dog, key="dog", location=self.plains)
        dog.go_through(way)
        self.assertEqual(dog.location, self.plains)
        self.assertIsInstance(dog.actions.current, Walk)
        dog.actions.current.finish_step()
        self.assertEqual(dog.location, there)

    def test_a_party_goes_as_fast_as_its_slowest(self):
        _there, way = self.next_area()
        dog = create_object(Dog, key="dog", location=self.plains)
        dog.owner_id = self.char1.id
        walk = self.char1.actions.start(Walk, exit_id=way.id)
        usual = walk.party_seconds(way)
        dog.injuries.hurt("sprain", 0.8, "left foreleg")
        self.assertGreater(walk.party_seconds(way), usual)

    def test_nothing_is_thrown_a_mile(self):
        _there, way = self.next_area()
        self.give("tools.Stone", "stone")
        self.call(CmdThrow(), f"stone {way.key}", "You can't throw anything that far.")
