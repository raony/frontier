"""Telling people outdoors when the weather turns, and what rain does to open fires."""

from __future__ import annotations

from evennia import SESSION_HANDLER, TICKER_HANDLER
from evennia.utils.search import search_tag

from world.utils import DisplayNameWrapper

from .outdoors import reaching, weather_at
from .weather import describe_change

WEATHER_CHECK_SECONDS = 20
WEATHER_TICKER = "weather"
PUTS_OUT_EMBERS = 2
PUTS_OUT_FLAMES = 3


def watch_the_weather(*args, **kwargs) -> None:
    from .shelter import wear_down_shelters

    tell_everyone()
    rain_on_fires()
    wear_down_shelters()


def tell_everyone() -> None:
    """Tell each player out in the open what has changed since the last look."""
    for puppet in {session.puppet for session in SESSION_HANDLER.get_sessions() if session.puppet}:
        tell(puppet)


def tell(creature) -> None:
    location = creature.location
    weather = weather_at(location)
    before = creature.ndb.weather_seen
    creature.ndb.weather_seen = (location.id, weather) if weather is not None else None
    if weather is None or not before or before[0] != location.id or not getattr(creature, "is_aware", True):
        return
    change = describe_change(before[1], weather)
    if change:
        creature.msg(change)


def drowns(obj, embers: bool = False) -> bool:
    """Whether the rain that gets to `obj` is too much for a fire there."""
    weather = reaching(obj)
    return weather is not None and weather.strength >= (PUTS_OUT_EMBERS if embers else PUTS_OUT_FLAMES)


def rain_on_fires() -> None:
    for fire in search_tag("lit", category="light"):
        if not fire.is_typeclass("typeclasses.light.Campfire", exact=False) or fire.location is None:
            continue
        if drowns(fire, embers=fire.is_embers):
            fire.light.extinguish()
            name = DisplayNameWrapper(fire, capitalize=True, command_narration=True)
            fire.location.msg_contents("$obj(fire) hisses and goes out in the rain.", mapping={"fire": name})


def start_watching_the_weather() -> None:
    TICKER_HANDLER.add(WEATHER_CHECK_SECONDS, watch_the_weather, idstring=WEATHER_TICKER, persistent=True)
