"""Tests for outdoor rooms lit by the sun."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from world.gameclock import GameDateTime


class TestExternalRoomSunlight(EvenniaTest):
    def setUp(self):
        super().setUp()
        self.outside = create_object("typeclasses.rooms.ExternalRoom", key="Field")
        self.walker = create_object("typeclasses.characters.Character", key="Walker", location=self.outside)

    def at_hour(self, hour):
        return patch("world.gameclock.now", return_value=GameDateTime(1, 1, 1, hour, 0, 0))

    def test_external_room_is_tagged(self):
        self.assertTrue(self.outside.tags.has("external", category="environment"))
        self.assertTrue(self.outside.tags.has("light_source", category="vision"))

    def test_can_see_at_noon(self):
        with self.at_hour(12):
            self.assertEqual(self.outside.light.level, 100)
            self.assertTrue(self.walker.vision.can_see)

    def test_cannot_see_at_midnight(self):
        with self.at_hour(0):
            self.assertEqual(self.outside.light.level, 0)
            self.assertFalse(self.walker.vision.can_see)

    def test_indoor_room_stays_dark_at_noon(self):
        self.walker.location = self.room1
        with self.at_hour(12):
            self.assertFalse(self.walker.vision.can_see)
