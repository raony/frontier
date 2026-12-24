"""What the sky tells people outdoors as the day goes by."""

from unittest.mock import patch

from evennia import create_object
from evennia.utils.test_resources import EvenniaTest

from typeclasses.characters import Character
from world import ingame_time
from world.geography.places import Area

DAY = 24 * 3600


def at(hour: float, day: int = 0) -> float:
    return day * DAY + hour * 3600


class TestMoments(EvenniaTest):
    def test_a_moment_is_told_once_it_has_gone_by(self):
        self.assertIsNone(ingame_time.moment_between(at(17.5), at(17.9)))
        self.assertIn("sun sets", ingame_time.moment_between(at(17.99), at(18.0)))
        self.assertIsNone(ingame_time.moment_between(at(18.0), at(18.1)))

    def test_only_the_latest_moment_after_a_gap(self):
        self.assertEqual(ingame_time.moment_between(at(17.5), at(20)), "Night falls.")

    def test_across_midnight(self):
        self.assertEqual(ingame_time.moment_between(at(19.5), at(1, day=1)), "Night falls.")


class TestWatchingTheSky(EvenniaTest):
    character_typeclass = Character

    def setUp(self):
        super().setUp()
        self.addCleanup(setattr, ingame_time, "_last_look", None)
        self.area = create_object(Area, key="Plain")
        self.char1.move_to(self.area, quiet=True, move_type="teleport")

    def look(self, before: float, after: float) -> list[str]:
        ingame_time._last_look = before
        with patch("world.gameclock.now_seconds", return_value=after), patch.object(self.char1, "msg") as msg:
            ingame_time.watch_the_sky()
        return [str(call.kwargs.get("text") or call.args[0]) for call in msg.call_args_list]

    def test_nightfall_reaches_a_generated_area(self):
        self.assertIn("Night falls.", "".join(self.look(at(19.5), at(19.7))))

    def test_a_clock_set_back_says_nothing(self):
        self.assertEqual(self.look(at(20), at(12)), [])

    def test_indoors_nothing_is_seen(self):
        self.char1.move_to(self.room1, quiet=True, move_type="teleport")
        self.assertEqual(self.look(at(19.5), at(19.7)), [])

    def test_a_late_timer_does_not_lose_the_next_moment(self):
        self.assertIn("sets", "".join(self.look(at(17.9), at(18.4))))
        self.assertIn("Dusk", "".join(self.look(at(18.4), at(19.1))))

    def test_asleep_you_do_not_see_it(self):
        self.char1.fall_asleep()
        ingame_time._last_look = at(17.9)
        with (
            patch("world.gameclock.now_seconds", return_value=at(18.1)),
            patch("evennia.objects.objects.DefaultObject.msg") as msg,
        ):
            ingame_time.watch_the_sky()
        self.assertEqual(msg.call_args_list, [])
