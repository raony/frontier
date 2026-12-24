"""What the sky tells people outdoors as the day goes by: dawn, sunrise, sunset, nightfall,
and a moon bright enough to see by.

A shared ticker compares the in-game clock with the last time it looked and
announces the moment that has gone by. Nothing is scheduled ahead, so a late timer,
a server reload or a changed clock can delay a message by seconds but never lose
the ones that follow.
"""

from __future__ import annotations

from evennia import TICKER_HANDLER
from evennia.scripts.models import ScriptDB
from evennia.utils.search import search_typeclass

from world import gameclock, moon
from world.climate.outdoors import weather_at
from world.climate.watch import start_watching_the_weather

SKY_CHECK_SECONDS = 3
SKY_TICKER = "sky"
DAY_SECONDS = 24 * 3600
LONGEST_LOOK_BACK = 3600
RETIRED_SCRIPTS = ("at sunrise", "at sunset")

ENOUGH_TO_SEE = 20
NIGHTFALL = "Night falls."

SKY_MOMENTS = (
    (5.5, "The eastern sky pales; there is light enough to see by."),
    (6.0, "The sun rises from the eastern horizon."),
    (17.0, "The sun sinks low in the west; it will set within the hour."),
    (18.0, "The sun sets beyond the western horizon."),
    (19.0, "Dusk deepens; soon it will be too dark to see."),
    (19.6, NIGHTFALL),
)

BEHIND_CLOUDS = {
    "The eastern sky pales; there is light enough to see by.": "The clouds turn grey; there is light enough to see by.",
    "The sun rises from the eastern horizon.": "Behind the clouds the sun comes up.",
    "The sun sinks low in the west; it will set within the hour.": "The light behind the clouds is fading; sunset is near.",
    "The sun sets beyond the western horizon.": "Somewhere behind the clouds the sun sets.",
}

_last_look: float | None = None


def moment_between(before: float, after: float) -> str | None:
    """The latest sky moment in the stretch (before, after] of absolute game seconds."""
    day_start = after - after % DAY_SECONDS
    today = gameclock.GameDateTime.from_seconds(after)
    moments = [
        (day + gameclock.sun_hour(hour, today) * 3600, text)
        for day in (day_start - DAY_SECONDS, day_start)
        for hour, text in SKY_MOMENTS
    ]
    passed = [text for at, text in sorted(moments) if before < at <= after]
    return passed[-1] if passed else None


def nightfall_text(text: str, at: gameclock.GameDateTime) -> str:
    if text == NIGHTFALL and moon.moonlight_level(at) >= ENOUGH_TO_SEE:
        return f"Night falls, and {moon.describe_moon(at)} lights the open land."
    return text


def moonlight_change(before: float, after: float) -> str | None:
    """What to tell when the moon starts or stops lighting the night."""
    was, now = (gameclock.GameDateTime.from_seconds(moment) for moment in (before, after))
    if max(gameclock.sunlight_level(was), gameclock.sunlight_level(now)) >= ENOUGH_TO_SEE:
        return None
    lit_before, lit = (moon.moonlight_level(at) >= ENOUGH_TO_SEE for at in (was, now))
    if lit and not lit_before:
        return "The moon climbs, and the open land comes out of the dark."
    if lit_before and not lit:
        return "The moon sinks low, and the land goes dark."
    return None


def overcast(room) -> bool:
    weather = weather_at(room)
    return weather is not None and weather.overcast


def announce_outdoors(text: str) -> None:
    """Tell everyone under the open sky who is awake to see it."""
    for room in search_typeclass("typeclasses.rooms.ExternalRoom", include_children=True):
        room.msg_contents(BEHIND_CLOUDS.get(text, text) if overcast(room) else text, from_obj=room)


def watch_the_sky(*args, **kwargs) -> None:
    """Announce what has changed in the sky since the last look."""
    global _last_look
    now = gameclock.now_seconds()
    before = _last_look
    _last_look = now
    if before is None or now <= before:
        return
    before = max(before, now - LONGEST_LOOK_BACK)
    text = moment_between(before, now)
    if text:
        text = nightfall_text(text, gameclock.GameDateTime.from_seconds(now))
    else:
        text = moonlight_change(before, now)
    if text:
        announce_outdoors(text)


def start_time_events() -> None:
    """Start watching the sky from this moment on (at server start and when the clock is set)."""
    global _last_look
    for script in ScriptDB.objects.filter(db_key__in=RETIRED_SCRIPTS):
        script.delete()
    _last_look = gameclock.now_seconds()
    start_watching_the_weather()
    TICKER_HANDLER.add(SKY_CHECK_SECONDS, watch_the_sky, idstring=SKY_TICKER, persistent=True)
