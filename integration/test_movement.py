"""Walking between rooms through exits."""

import pytest


@pytest.fixture
def two_rooms(admin, room):
    creek = admin.lit_room("Creek")
    admin.exit("east", room, creek, "typeclasses.exits.EasyExit")
    admin.exit("west", creek, room, "typeclasses.exits.EasyExit")
    return room, creek


def test_player_walks_between_rooms(player, two_rooms):
    assert "Creek" in player.send("east")
    assert "Exits: west" in player.send("look")
    assert "Room test_player_walks_between_rooms" in player.send("west")


def test_other_players_see_arrival_and_departure(make_player, two_rooms):
    room, creek = two_rooms
    walker = make_player(room)
    watcher = make_player(creek)
    walker.send("east")
    assert f"{walker.name} arrives" in watcher.read(quiet=0.5)
    walker.send("west")
    assert f"{walker.name} is leaving" in watcher.read(quiet=0.5)


def test_unknown_direction_is_rejected(player, two_rooms):
    assert "not available" in player.send("north")


@pytest.mark.xfail(reason="Exit.at_post_traverse calls increase_tiredness(), which no longer exists", strict=True)
def test_walking_through_exit_makes_player_tired(player, two_rooms):
    player.send("east")
    player.send("west")
    assert "Tiredness: tired" in player.send("status")
