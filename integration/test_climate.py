"""Weather and seasons out in the land."""

import pytest


@pytest.fixture
def outdoors(player, admin):
    admin.run("@worldmap")
    start = admin.eval("__import__('world.geography.places', fromlist=['x']).area_at(__import__('world.geography.lattice', fromlist=['x']).Hex(0, 0)).dbref")
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(start)}, quiet=True)")
    player.read(quiet=0.3)
    yield player
    admin.run("@weather clear", expect="held")


def watch(admin):
    admin.py("__import__('world.climate.watch', fromlist=['x']).watch_the_weather()")


def test_rain_is_seen_felt_and_told(outdoors, admin):
    assert "The sky is clear." in outdoors.send("look")
    watch(admin)
    admin.run("@weather rain", expect="held")
    watch(admin)
    assert "It starts to rain." in outdoors.read(expect="rain")
    assert "It is raining." in outdoors.send("weather")
    assert "Clouds hide the sun." in outdoors.send("time")
    admin.run("@weather clear", expect="held")
    watch(admin)
    assert "The rain stops." in outdoors.read(expect="stops")


def test_no_fire_catches_in_the_rain(outdoors, admin):
    for typeclass, key in (("Firewood", "firewood"), ("Tinderbox", "tinderbox")):
        admin.create(f"typeclasses.light.{typeclass}", key, outdoors.dbref)
    admin.run("@weather rain", expect="held")
    assert "The rain drowns every spark" in outdoors.send("build fire")


def test_the_date_names_the_season(player):
    assert "early spring" in player.send("date")


def test_indoors_there_is_no_weather(player, admin):
    inside = admin.dark_room("Cellar")
    admin.teleport(player.dbref, inside)
    assert "You can't tell the weather from here." in player.send("weather")


def test_camping_in_the_rain(outdoors, admin):
    for _ in range(5):
        admin.create("typeclasses.light.Firewood", "firewood", outdoors.dbref)
    admin.create("typeclasses.light.Tinderbox", "tinderbox", outdoors.dbref)
    admin.py("import world.actions.action as t; t.TIME_SCALE = 0.005")
    try:
        admin.run("@weather rain", expect="held")
        me = admin.obj(outdoors.dbref)
        admin.py(f"[{me}.wet.tick(1/6) for _ in range(12)]")
        assert "You are soaked to the skin." in outdoors.read(expect="soaked")
        outdoors.send("build shelter")
        outdoors.read(expect="You build a lean-to", timeout=20)
        outdoors.send("build fire")
        outdoors.read(expect="You build a campfire", timeout=20)
        admin.py(f"[{me}.wet.tick(1/6) for _ in range(12)]")
        assert "You are dry again." in outdoors.read(expect="dry again")
    finally:
        admin.py("import world.actions.action as t; t.TIME_SCALE = 1.0")
