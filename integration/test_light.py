"""Torches, candles and darkness."""

import time

import pytest


@pytest.fixture
def cellar(admin, make_player):
    room = admin.dark_room("Cellar")
    return room


def test_torch_lights_a_dark_room(make_player, admin, cellar):
    player = make_player(cellar)
    admin.create("typeclasses.light.Torch", "torch", cellar)
    admin.create("typeclasses.light.Tinderbox", "tinderbox", cellar)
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
    admin.create("typeclasses.light.Torch", "torch", cellar)
    player.send("get torch")
    assert "You have nothing to light it with." in player.send("light torch")


def test_someone_elses_torch_lights_the_room(make_player, admin, cellar):
    bearer = make_player(cellar)
    companion = make_player(cellar)
    admin.create("typeclasses.light.Torch", "torch", cellar)
    admin.create("typeclasses.light.Tinderbox", "tinderbox", cellar)
    bearer.send("get torch")
    bearer.send("light torch")
    companion.read(expect="lights torch")
    assert "Cellar" in companion.send("look")


def test_torch_burns_out(make_player, admin, cellar):
    player = make_player(cellar)
    watcher = make_player(cellar)
    torch = admin.create("typeclasses.light.Torch", "torch", cellar)
    admin.create("typeclasses.light.Tinderbox", "tinderbox", cellar)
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
    admin.create("typeclasses.light.Torch", "torch", admin.eval(f"{admin.obj(player.dbref)}.location.dbref"))
    admin.create("typeclasses.light.Tinderbox", "tinderbox", admin.eval(f"{admin.obj(player.dbref)}.location.dbref"))
    player.send("get torch")
    admin.set_time("23:00")
    assert "It's too dark to see anything." in player.send("look")
    player.send("light torch")
    assert "Room" in player.send("look")


def test_lantern_burns_oil(make_player, admin, cellar):
    player = make_player(cellar)
    admin.create("typeclasses.light.Lantern", "lantern", cellar)
    admin.create("typeclasses.light.Tinderbox", "tinderbox", cellar)
    flask = admin.create("world.physical.liquid.LiquidContainer", "flask", cellar)
    oil = admin.create("world.physical.liquid.Oil", "oil", cellar)
    admin.py(f"{admin.obj(oil)}.weight.value = 500; {admin.obj(oil)}.move_to({admin.obj(flask)}, quiet=True)")
    player.send("get lantern")
    assert "lantern is burnt out." in player.send("light lantern")
    player.send("get flask")
    assert "You fill the lantern from oil." in player.send("fill lantern = flask")
    assert "You light lantern." in player.send("light lantern")
    assert "Cellar" in player.send("look")


def test_cannot_put_water_in_a_lantern(player, admin, room):
    admin.create("typeclasses.light.Lantern", "lantern", room)
    skin = admin.create("world.physical.liquid.LiquidContainer", "waterskin", room)
    water = admin.create("world.physical.liquid.Water", "water", room)
    admin.py(f"{admin.obj(water)}.weight.value = 500; {admin.obj(water)}.move_to({admin.obj(skin)}, quiet=True)")
    player.send("get lantern")
    player.send("get waterskin")
    assert "You can't fill lantern with water." in player.send("fill lantern = waterskin")


def test_campfire(make_player, admin, cellar):
    builder = make_player(cellar)
    companion = make_player(cellar)
    admin.create("typeclasses.light.Firewood", "log", cellar)
    admin.create("typeclasses.light.Firewood", "branch", cellar)
    admin.create("typeclasses.light.Tinderbox", "tinderbox", cellar)
    admin.py("import world.actions.action as a; a.TIME_SCALE = 0.02")
    try:
        assert "You start building a fire." in builder.send("build fire")
        builder.read(expect="You build a campfire and light it.", timeout=15)
    finally:
        admin.py("import world.actions.action as a; a.TIME_SCALE = 1.0")
    assert "There is already a fire here." in builder.send("build fire")
    assert "campfire (lit)" in companion.send("look")
    assert "You'd burn your hands." in companion.send("get campfire")
    assert "You add branch to the fire." in builder.send("feed campfire with branch")
    assert "You have no firewood to add." in builder.send("feed campfire")


def test_a_campfire_dies_down_to_embers_and_flares_up_when_fed(make_player, admin, cellar):
    player = make_player(cellar)
    fire = admin.create("typeclasses.light.Campfire", "campfire", cellar)
    admin.create("typeclasses.light.Firewood", "log", cellar)
    admin.py(f"{admin.obj(fire)}.kindle(12)")
    assert "Campfire dies down to glowing embers." in player.read(expect="embers", timeout=10)
    assert "campfire (glowing embers)" in player.send("look")
    fed = player.send("feed campfire")
    assert "The embers catch and the fire flares up again." in fed
    assert "campfire (lit)" in player.send("look")
