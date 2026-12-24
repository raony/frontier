"""Memories of the land fade, slower for those at home in the wilderness."""

import math
from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world import gameclock
from world.geography import marks, memory
from world.geography.lattice import Hex
from world.geography.places import connect, ensure_area
from world.geography.worldmap import seed_starter_map


class TestFadingMemory(EvenniaTest):
    def setUp(self):
        super().setUp()
        seed_starter_map()
        self.here = ensure_area(Hex(0, 0))
        self.north = ensure_area(Hex(0, -1))
        connect(self.here, self.north)
        connect(self.north, self.here)
        self.alice = create_object("world.living.people.Person", key="alice", location=self.here)
        self.alice.stop_metabolism()
        self.start = gameclock.now_seconds()

    def after(self, days):
        return patch("world.geography.memory.gameclock.now_seconds", return_value=self.start + days * 86400)

    def path(self):
        return memory.known_path(self.alice, self.here, self.north)

    def test_a_way_walked_once_fades(self):
        memory.remember_route(self.alice, self.here, self.north)
        with self.after(9):
            self.assertEqual(self.path(), [self.north.id])
        with self.after(12):
            self.assertIsNone(self.path())

    def test_walking_it_again_makes_it_last(self):
        for day in (0, 1, 2):
            with self.after(day):
                memory.remember_route(self.alice, self.here, self.north)
        with self.after(25):
            self.assertIsNotNone(self.path())

    def test_there_and_back_counts_once(self):
        memory.remember_route(self.alice, self.here, self.north)
        memory.remember_route(self.alice, self.north, self.here)
        with self.after(12):
            self.assertIsNone(self.path())

    def test_a_forgotten_way_starts_over(self):
        for day in (0, 1, 2):
            with self.after(day):
                memory.remember_route(self.alice, self.here, self.north)
        with self.after(60):
            memory.remember_route(self.alice, self.here, self.north)
        with self.after(75):
            self.assertIsNone(self.path())

    def test_skill_keeps_it_in_mind(self):
        self.assertEqual(memory.lasting_days(self.alice), 10)
        self.alice.set_skill_value("wilderness", 1.5)
        self.assertEqual(memory.lasting_days(self.alice), 75)
        self.alice.set_skill_value("wilderness", 3)
        self.assertEqual(memory.lasting_days(self.alice), math.inf)

    def test_new_ways_teach_more_than_known_ones(self):
        memory.remember_route(self.alice, self.here, self.north)
        first = self.alice.get_skill_value("wilderness")
        memory.remember_route(self.alice, self.here, self.north)
        self.assertLess(self.alice.get_skill_value("wilderness") - first, first)

    def test_ways_known_from_before_hold(self):
        self.alice.attributes.add(memory.ROUTES, {self.here.id: [self.north.id]}, category=memory.MEMORY)
        with self.after(500):
            self.assertEqual(self.path(), [self.north.id])

    def test_water_stays_in_mind_longer(self):
        spring = create_object("world.physical.liquid.WaterSource", key="spring", location=self.here)
        memory.remember_water(self.alice, spring)
        with self.after(25):
            self.assertIn(self.here.id, memory.known_water(self.alice))
        with self.after(35):
            self.assertEqual(memory.known_water(self.alice), {})

    def test_marks_fade_unless_visited(self):
        marks.put_mark(self.alice, "camp")
        with self.after(20):
            marks.renew_marks_in(self.alice, self.here)
        with self.after(60):
            self.assertIn("camp", marks.marks(self.alice))
        with self.after(90):
            self.assertEqual(marks.marks(self.alice), {})
            marker = marks.target_of(marks.all_marks(self.alice)["camp"])
            marks.put_mark(self.alice, "camp")
            self.assertIsNone(marker.pk)
