"""Torches, candles and darkness."""

import time

import pytest


@pytest.fixture
def cellar(admin, make_player):
    room = admin.dark_room("Cellar")
    return room


def test_torch_lights_a_dark_room(make_player, admin, cellar):
    player = make_player(cellar)
    admin.create("typeclasses.objects.Torch", "torch", cellar)
    admin.create("typeclasses.objects.Tinderbox", "tinderbox", cellar)
    assert "It's too dark to see anything." in player.send("look")
    player.send("get torch")
    assert "You light torch." in player.send("light torch")
    look = player.send("look")
    assert "Cellar" in look
    assert "tinderbox" in look
    assert "Right hand: a torch ░ (lit)" in player.send("inventory")
    assert "You put out torch." in player.send("extinguish torch")
    assert "It's too dark to see anything." in player.send("look")


def test_lighting_needs_fire(make_player, admin, cellar):
    player = make_player(cellar)
    admin.create("typeclasses.objects.Torch", "torch", cellar)
    player.send("get torch")
    assert "You have nothing to light it with." in player.send("light torch")


def test_someone_elses_torch_lights_the_room(make_player, admin, cellar):
    bearer = make_player(cellar)
    companion = make_player(cellar)
    admin.create("typeclasses.objects.Torch", "torch", cellar)
    admin.create("typeclasses.objects.Tinderbox", "tinderbox", cellar)
    bearer.send("get torch")
    bearer.send("light torch")
    assert "Cellar" in companion.send("look")


def test_torch_burns_out(make_player, admin, cellar):
    player = make_player(cellar)
    watcher = make_player(cellar)
    torch = admin.create("typeclasses.objects.Torch", "torch", cellar)
    admin.create("typeclasses.objects.Tinderbox", "tinderbox", cellar)
    admin.py(f"{admin.obj(torch)}.attributes.add('fuel', 12, category='light')")
    player.send("get torch")
    player.send("light torch")
    watcher.read(quiet=0.3)
    time.sleep(2.5)
    assert "torch burns out." in player.read(quiet=0.5)
    assert f"{player.name.capitalize()}'s torch burns out." in watcher.read(quiet=0.3)
    assert "It's too dark to see anything." in player.send("look")
    assert "torch is burnt out." in player.send("light torch")


def test_torch_at_night(player, admin, clock):
    admin.create("typeclasses.objects.Torch", "torch", admin.eval(f"{admin.obj(player.dbref)}.location.dbref"))
    admin.create("typeclasses.objects.Tinderbox", "tinderbox", admin.eval(f"{admin.obj(player.dbref)}.location.dbref"))
    player.send("get torch")
    admin.set_time("23:00")
    assert "It's too dark to see anything." in player.send("look")
    player.send("light torch")
    assert "Room" in player.send("look")
