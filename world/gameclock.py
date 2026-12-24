"""The in-game clock and calendar.

Game time is derived from Evennia's server runtime:

    game seconds = TIME_GAME_EPOCH + (runtime - gametime_offset) * TIME_FACTOR

`runtime` only advances while the server is running, so the world is frozen
while it is down. The calendar comes from `settings.TIME_UNITS` (30-day months,
12-month years). Months and days are 1-based for display and input.

Setting the clock shifts Evennia's persistent `gametime_offset` instead of
editing settings, so the change applies immediately and survives reloads.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from django.conf import settings
from evennia.server.models import ServerConfig
from evennia.utils import gametime


def _units() -> dict[str, int]:
    return settings.TIME_UNITS


@dataclass(frozen=True)
class GameDateTime:
    year: int
    month: int
    day: int
    hour: int
    minute: int
    second: int

    def __str__(self) -> str:
        return (
            f"Year {self.year}, month {self.month}, day {self.day}, "
            f"{self.hour:02}:{self.minute:02}:{self.second:02}"
        )

    @property
    def fractional_hour(self) -> float:
        return self.hour + self.minute / 60 + self.second / 3600

    def to_seconds(self) -> int:
        units = _units()
        return (
            self.year * units["year"]
            + (self.month - 1) * units["month"]
            + (self.day - 1) * units["day"]
            + self.hour * units["hour"]
            + self.minute * units["min"]
            + self.second
        )

    @classmethod
    def from_seconds(cls, seconds: float) -> "GameDateTime":
        units = _units()
        remaining = math.floor(round(seconds, 6))
        year, remaining = divmod(remaining, units["year"])
        month, remaining = divmod(remaining, units["month"])
        day, remaining = divmod(remaining, units["day"])
        hour, remaining = divmod(remaining, units["hour"])
        minute, second = divmod(remaining, units["min"])
        return cls(year, month + 1, day + 1, hour, minute, second)

    def validate(self) -> None:
        units = _units()
        months_per_year = units["year"] // units["month"]
        days_per_month = units["month"] // units["day"]
        if self.year < 0:
            raise ValueError("Year must not be negative.")
        if not 1 <= self.month <= months_per_year:
            raise ValueError(f"Month must be between 1 and {months_per_year}.")
        if not 1 <= self.day <= days_per_month:
            raise ValueError(f"Day must be between 1 and {days_per_month}.")
        if not (0 <= self.hour < 24 and 0 <= self.minute < 60 and 0 <= self.second < 60):
            raise ValueError("Time must be between 00:00:00 and 23:59:59.")


def now() -> GameDateTime:
    """The current in-game date and time."""
    return GameDateTime.from_seconds(gametime.gametime(absolute=True))


def set_now(target: GameDateTime) -> None:
    """Move the clock so the current in-game time becomes `target`."""
    target.validate()
    delta_game_seconds = target.to_seconds() - gametime.gametime(absolute=True)
    offset = gametime.GAME_TIME_OFFSET - delta_game_seconds / settings.TIME_FACTOR
    gametime.GAME_TIME_OFFSET = offset
    ServerConfig.objects.conf("gametime_offset", offset)

    from world.ingame_time import start_time_events

    start_time_events()


def set_time_of_day(hour: int, minute: int = 0, second: int = 0) -> None:
    """Change the time of day, keeping the current date."""
    current = now()
    set_now(GameDateTime(current.year, current.month, current.day, hour, minute, second))


def year_share(at: GameDateTime | None = None) -> float:
    """How far into the year it is, 0 to 1."""
    at = at or now()
    units = _units()
    return ((at.month - 1) * units["month"] + (at.day - 1) * units["day"]) / units["year"]


LONGEST_SHIFT_HOURS = 2.0


def daylight_shift(at: GameDateTime | None = None) -> float:
    """Hours the sun rises earlier and sets later than at the year's start, when day and
    night are equal: most as summer begins (month 4), least (negative) as winter does."""
    return LONGEST_SHIFT_HOURS * math.sin(2 * math.pi * year_share(at))


DAWN_START_HOUR = 5
DAWN_END_HOUR = 7
DUSK_START_HOUR = 18
DUSK_END_HOUR = 20


def sunlight_level(at: GameDateTime | None = None) -> int:
    """Sunlight from 0 (night) to 100 (day), ramping linearly at dawn and dusk."""
    at = at or now()
    hour, shift = at.fractional_hour, daylight_shift(at)
    since_dawn = hour - (DAWN_START_HOUR - shift)
    till_dark = DUSK_END_HOUR + shift - hour
    ramp = min(since_dawn / (DAWN_END_HOUR - DAWN_START_HOUR), till_dark / (DUSK_END_HOUR - DUSK_START_HOUR))
    return round(100 * min(1.0, max(0.0, ramp)))


def describe_sun(at: GameDateTime | None = None) -> str:
    at = at or now()
    hour, shift = at.fractional_hour, daylight_shift(at)
    if hour < DAWN_START_HOUR - shift or hour >= DUSK_END_HOUR + shift:
        return "The sun is below the horizon."
    if hour < DAWN_END_HOUR - shift:
        return "The sun is rising over the eastern horizon."
    if hour >= DUSK_START_HOUR + shift:
        return "The sun is setting beyond the western horizon."
    if hour < 10:
        return "The sun hangs low in the morning sky."
    if hour < 14:
        return "The sun stands high overhead."
    return "The sun drifts west in the afternoon."


def describe_span(seconds: float) -> str:
    """A rough length of game time, as a person would put it: 'about 25 minutes',
    'about an hour and a half'."""
    minutes = seconds / 60
    if minutes < 55:
        return f"about {max(5, int(round(minutes / 5)) * 5)} minutes"
    halves = max(2, int(round(minutes / 30)))
    hours, half = divmod(halves, 2)
    if hours == 1:
        return "about an hour and a half" if half else "about an hour"
    return f"about {hours} and a half hours" if half else f"about {hours} hours"


def describe_real(game_seconds: float) -> str:
    """How long `game_seconds` of game time last in real time: '30 s', '4 min', '1 h 40 min'."""
    real = game_seconds / settings.TIME_FACTOR
    if real < 60:
        return f"{max(5, int(round(real / 5)) * 5)} s"
    minutes = int(round(real / 60))
    hours, minutes = divmod(minutes, 60)
    if not hours:
        return f"{minutes} min"
    return f"{hours} h {minutes} min" if minutes else f"{hours} h"


def describe_span_and_real(game_seconds: float) -> str:
    """A rough game-time length followed by the real time in brackets:
    'about 4 hours (40 min real time)'."""
    return f"{describe_span(game_seconds)} ({describe_real(game_seconds)} real time)"


SPAN = re.compile(r"^(?:for\s+)?(\d+(?:[.,]\d+)?)\s*(h|hrs?|hours?|m|mins?|minutes?)$", re.IGNORECASE)


def parse_span(text: str) -> float | None:
    """Game seconds in '4h', '90m', '2 hours', 'for 1.5 hours'; None if it isn't a span."""
    match = SPAN.match(text.strip())
    if not match:
        return None
    amount = float(match.group(1).replace(",", "."))
    return amount * (3600 if match.group(2).lower().startswith("h") else 60)


MOMENTS = {
    "dawn": 5.5,
    "first light": 5.5,
    "sunrise": 6.0,
    "morning": 7.0,
    "noon": 12.0,
    "midday": 12.0,
    "sunset": 18.0,
    "dusk": 19.0,
    "nightfall": 19.6,
    "night": 19.6,
    "dark": 19.6,
    "midnight": 24.0,
}
UNTIL = re.compile(r"^(.*?)\s*\b(?:until|till)\s+(?:the\s+)?(.+)$", re.IGNORECASE)
TRAILING_SPAN = re.compile(
    r"^(.*?)\s*\b((?:for\s+)?\d+(?:[.,]\d+)?\s*(?:h|hrs?|hours?|m|mins?|minutes?))$", re.IGNORECASE
)


FIXED_MOMENTS = ("morning", "noon", "midday", "midnight")


def sun_hour(hour: float, at: GameDateTime | None = None) -> float:
    """The hour the sun is today where it is at `hour` when day and night are equal."""
    return hour - daylight_shift(at) if hour < 12 else hour + daylight_shift(at)


def seconds_until(moment: str) -> float | None:
    """Game seconds from now to the next dawn, noon, dusk...; None for an unknown word."""
    moment = moment.strip().lower()
    hour = MOMENTS.get(moment)
    if hour is None:
        return None
    if moment not in FIXED_MOMENTS:
        hour = sun_hour(hour, GameDateTime.from_seconds(now_seconds()))
    left = (hour * 3600 - now_seconds()) % (24 * 3600)
    return left or 24 * 3600


def split_span(text: str) -> tuple[str, float | None]:
    """Take a length of time off the end of `text`: 'for firewood 2h' gives
    ('for firewood', 7200.0) and 'until dusk' the seconds left until then. Without one
    the text comes back whole, with None."""
    text = text.strip()
    until = UNTIL.match(text)
    if until:
        seconds = seconds_until(until.group(2))
        return (until.group(1).strip(), seconds) if seconds is not None else (text, None)
    span = TRAILING_SPAN.match(text)
    if span:
        return span.group(1).strip(), parse_span(span.group(2))
    return text, None


def now_seconds() -> float:
    """The current game time as absolute game seconds."""
    return gametime.gametime(absolute=True)
