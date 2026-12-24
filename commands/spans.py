"""Doing something for a while: `forage 4h`, `search for firewood until dusk`, `rest 2h`.

A command takes the time off the end of its arguments with `gameclock.split_span` and
starts its action with `start_for`; the action itself needs nothing special (see
stints in `world.actions.action`).
"""

from __future__ import annotations

from world import gameclock
from world.actions import ActionFailed

LONGEST_HOURS = 24


def check_span(seconds: float | None) -> None:
    """Raise ActionFailed for a stretch of time nobody can plan for."""
    if seconds is not None and seconds > LONGEST_HOURS * 3600:
        raise ActionFailed("You can't plan that far ahead; a day at most.")


def intention(seconds: float, doing: str = "keep at it") -> str:
    return f"You mean to {doing} for {gameclock.describe_span_and_real(seconds)}."


def start_for(command, action_class, announcement: str, seconds: float | None = None, mapping=None, **attributes) -> bool:
    """Start an action for `command`'s caller, for `seconds` of game time if given.

    Announces it to the room and tells the caller how long it will take; tells why
    when it can't be done. True if it started.
    """
    caller = command.caller
    try:
        check_span(seconds)
        if seconds is not None:
            attributes["until"] = gameclock.now_seconds() + seconds
        caller.actions.start(action_class, **attributes)
    except ActionFailed as failed:
        caller.msg(str(failed))
        return False
    command.send_room_message(announcement, mapping=mapping)
    if seconds is not None:
        caller.msg(intention(seconds))
    return True
