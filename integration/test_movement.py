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
    assert f"{walker.name.capitalize()} walks in from" in watcher.read(quiet=0.5)
    walker.send("west")
    assert f"{walker.name.capitalize()} walks away, heading for" in watcher.read(quiet=0.5)


def test_unknown_direction_is_rejected(player, two_rooms):
    assert "You can't go that way." in player.send("north")
    assert "not available" in player.send("dance")


def test_walking_through_exit_makes_player_tired(player, admin, two_rooms):
    admin.py(f"{admin.obj(player.dbref)}.tiredness.value = 9.5")
    output = player.send("east")
    assert "You feel a bit tired." in output
    assert "Tiredness: a bit tired" in player.send("status")


def tiredness(admin, player):
    return float(admin.eval(f"{admin.obj(player.dbref)}.tiredness.value"))


def test_carrying_in_hands_tires_more_than_in_a_backpack(player, admin, two_rooms):
    room, _creek = two_rooms
    sack = admin.create("typeclasses.objects.Item", "sack of stones", room)
    admin.py(f"{admin.obj(sack)}.weight.value = 9000")
    admin.create("typeclasses.objects.Backpack", "backpack", room)

    player.send("get sack of stones")
    assert "Load: heavily burdened" in player.send("status")
    before = tiredness(admin, player)
    player.send("east")
    in_hands = tiredness(admin, player) - before

    player.send("west")
    player.send("wear backpack")
    player.send("put sack of stones in backpack")
    before = tiredness(admin, player)
    player.send("east")
    in_backpack = tiredness(admin, player) - before

    assert in_hands > in_backpack > 2


def test_legless_player_crawls(make_player, admin, two_rooms):
    room, creek = two_rooms
    crawler = make_player(room)
    watcher = make_player(creek)
    admin.run(f"@sever {crawler.name} = left leg", expect="loses")
    admin.run(f"@sever {crawler.name} = right leg", expect="loses")
    before = tiredness(admin, crawler)
    assert "Creek" in crawler.send("east")
    assert tiredness(admin, crawler) - before >= 8
    assert f"{crawler.name.capitalize()} crawls in from Room" in watcher.read(quiet=0.5)


def test_limbless_player_cannot_move(player, admin, two_rooms):
    for part in ("left leg", "right leg", "left arm", "right arm"):
        admin.run(f"@sever {player.name} = {part}", expect="loses")
    assert "You can't move." in player.send("east")


def test_exhaustion_knocks_out_instead_of_killing(make_player, admin, two_rooms):
    room, _creek = two_rooms
    walker = make_player(room)
    watcher = make_player(room)
    admin.py(f"{admin.obj(walker.dbref)}.tiredness.value = 99")
    walker.send("east")
    assert "You are out cold." in walker.send("west")
    assert "You are out cold." in walker.send("stand")
    assert "You are out cold." in walker.send("status")
    assert admin.eval(f"{admin.obj(walker.dbref)}.is_dead") == "False"


def test_resting_players_stand_up_to_walk(player, two_rooms):
    player.send("rest")
    walked = player.send("east")
    assert walked.index("You stand up.") < walked.index("Creek")
    assert "You are already standing." in player.send("stand")
