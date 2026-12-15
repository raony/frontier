"""Travelling across generated land."""

import time

import pytest

FAST = "import world.actions.action as t; t.TIME_SCALE = 0.005"
NORMAL = "import world.actions.action as t; t.TIME_SCALE = 1.0"


@pytest.fixture
def traveller(player, admin):
    admin.run("@worldmap")
    start = admin.eval("__import__('world.geography.places', fromlist=['x']).area_at(__import__('world.geography.lattice', fromlist=['x']).Hex(0, 0)).dbref")
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(start)}, quiet=True)")
    admin.py(FAST)
    yield player
    admin.py(NORMAL)


def test_starting_area_shows_the_lands_around(traveller):
    seen = traveller.send("look")
    assert "Lone oak on a low rise" in seen
    assert "To the north" in seen


def test_travel_north_until_the_mountains_and_back(traveller):
    assert "You set off north." in traveller.send("travel north")
    arrived = traveller.read(expect="you have reached the mountains", timeout=30)
    assert "It is cold here." in arrived
    assert "Lone oak on a low rise" in traveller.send("travel")
    assert "You set off toward Lone oak on a low rise." in traveller.send("travel to lone oak")
    traveller.read(expect="You arrive at Lone oak on a low rise.", timeout=30)


def test_stop_halts_the_journey(traveller):
    traveller.send("travel east")
    assert "You stop travelling." in traveller.send("stop")
    assert "You aren't doing anything." in traveller.send("stop")


def test_the_sea_blocks_the_way(traveller):
    traveller.send("travel west")
    traveller.read(expect="The sea blocks your way|you have reached the coast", timeout=30)


def test_travel_needs_open_land(player):
    assert "You need to be out in the open to travel." in player.send("travel north")



def test_a_mile_takes_minutes_at_normal_speed(traveller, admin):
    admin.py(NORMAL)
    traveller.send("travel north")
    time.sleep(3)
    assert "Lone oak on a low rise" in traveller.send("look")
    assert "You are travelling north." in traveller.send("travel")


def test_stepping_between_areas_takes_time_and_shows_progress(traveller, admin):
    traveller.send("travel north")
    traveller.read(expect="you have reached the mountains", timeout=30)
    admin.py("import world.actions.action as t; t.TIME_SCALE = 0.03")
    assert "You head off south." in traveller.send("south")
    walking = traveller.read(expect=r"Walking south \.*X", timeout=15)
    assert "Walking south" in walking
    traveller.read(expect="Exits:", timeout=30)
    assert "You aren't doing anything." in traveller.send("stop")


def test_looking_out_over_the_land(traveller):
    assert "Farther off, mountains rise." in traveller.send("look north")
    assert "To the east" in traveller.send("look e")
