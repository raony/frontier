"""What the sky tells people outdoors as the day goes by: dawn, sunrise, sunset, nightfall.

A shared ticker compares the in-game clock with the last time it looked and
announces the moment that has gone by. Nothing is scheduled ahead, so a late timer,
a server reload or a changed clock can delay a message by seconds but never lose
the ones that follow.
"""

from __future__ import annotations

from evennia import TICKER_HANDLER
from evennia.scripts.models import ScriptDB
from evennia.utils.search import search_typeclass

from world import gameclock

SKY_CHECK_SECONDS = 3
SKY_TICKER = "sky"
DAY_SECONDS = 24 * 3600
LONGEST_LOOK_BACK = 3600
RETIRED_SCRIPTS = ("at sunrise", "at sunset")

SKY_MOMENTS = (
    (5.5, "The eastern sky pales; there is light enough to see by."),
    (6.0, "The sun rises from the eastern horizon."),
    (17.0, "The sun sinks low in the west; it will set within the hour."),
    (18.0, "The sun sets beyond the western horizon."),
    (19.0, "Dusk deepens; soon it will be too dark to see."),
    (19.6, "Night falls."),
)

_last_look: float | None = None


def moment_between(before: float, after: float) -> str | None:
    """The latest sky moment in the stretch (before, after] of absolute game seconds."""
    day_start = after - after % DAY_SECONDS
    moments = [
        (day + hour * 3600, text) for day in (day_start - DAY_SECONDS, day_start) for hour, text in SKY_MOMENTS
    ]
    passed = [text for at, text in sorted(moments) if before < at <= after]
    return passed[-1] if passed else None


def announce_outdoors(text: str) -> None:
    """Tell everyone under the open sky who is awake to see it."""
    for room in search_typeclass("typeclasses.rooms.ExternalRoom", include_children=True):
        room.msg_contents(text, from_obj=room)


def watch_the_sky(*args, **kwargs) -> None:
    """Announce what has changed in the sky since the last look."""
    global _last_look
    now = gameclock.now_seconds()
    before = _last_look
    _last_look = now
    if before is None or now <= before:
        return
    text = moment_between(max(before, now - LONGEST_LOOK_BACK), now)
    if text:
        announce_outdoors(text)


def start_time_events() -> None:
    """Start watching the sky from this moment on (at server start and when the clock is set)."""
    global _last_look
    for script in ScriptDB.objects.filter(db_key__in=RETIRED_SCRIPTS):
        script.delete()
    _last_look = gameclock.now_seconds()
    TICKER_HANDLER.add(SKY_CHECK_SECONDS, watch_the_sky, idstring=SKY_TICKER, persistent=True)
