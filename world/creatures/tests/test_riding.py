"""Tests for riding."""

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest


class TestRiding(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.rider = create_object("world.living.people.Person", key="rider", location=self.room1)
        self.horse = create_object("world.creatures.animals.Horse", key="horse", location=self.room1)
        self.exit = create_object("typeclasses.exits.HardExit", key="east", location=self.room1, destination=self.room2)
        self.rider.start_riding(self.horse)

    def test_states(self):
        self.assertEqual(self.rider.mount, self.horse)
        self.assertEqual(self.horse.rider, self.rider)
        self.assertIn("(ridden by you)", self.horse.get_display_name(self.rider))
        self.assertIn("(riding horse)", self.rider.get_display_name(self.char1))

    def test_horse_carries_the_rider_and_pays_the_effort(self):
        self.exit.at_traverse(self.rider, self.room2)
        self.assertEqual(self.horse.location, self.room2)
        self.assertEqual(self.horse.rider, self.rider)
        self.assertAlmostEqual(self.rider.tiredness.value, 30 * 0.2, places=3)
        self.assertAlmostEqual(self.horse.tiredness.value, 30 * (1 + self.rider.weight.total / 100000) / 4, places=3)

    def test_rider_weighs_on_the_horse(self):
        self.assertEqual(self.horse.burden.rider_weight, self.rider.weight.total)

    def test_teleporting_dismounts(self):
        self.rider.move_to(self.room2, quiet=True)
        self.assertIsNone(self.horse.rider)
        self.assertIsNone(self.horse.leader)

    def test_lame_horse_cannot_carry(self):
        for leg in ("left foreleg", "right foreleg", "left hind leg"):
            self.horse.body.lose(leg)
        self.assertFalse(self.rider.move_to(self.room2, move_type="traverse"))

    def test_dismount(self):
        self.rider.stop_riding()
        self.assertIsNone(self.rider.mount)
        self.exit.at_traverse(self.rider, self.room2)
        self.assertEqual(self.horse.location, self.room1)
