"""From a stone to a knife, a spear and a butchered deer."""

import pytest


@pytest.fixture
def plains(admin):
    admin.py(
        "from world.geography.worldmap import seed_starter_map; from world.geography.places import ensure_area;"
        " from world.geography.lattice import Hex; seed_starter_map(); ensure_area(Hex(0, 0))"
    )
    admin.run("@setdatetime 1-6-1 10:00", expect="It is now")
    admin.py("import world.actions.action as a; a.TIME_SCALE = 0.02")
    yield admin.eval(
        "__import__('world.geography.places', fromlist=['x']).area_at("
        "__import__('world.geography.lattice', fromlist=['x']).Hex(0, 0)).dbref"
    )
    admin.py("import world.actions.action as a; a.TIME_SCALE = 1.0")


def test_makes_a_spear_kills_a_deer_and_butchers_it(make_player, admin, plains):
    player = make_player(plains)
    me = admin.obj(player.dbref)
    assert "You need something to hunt with" in player.send("hunt")
    admin.py(f"{me}.stop_metabolism(); {me}.stop_wildlife()")
    for typeclass, key in (("tools.Stone", "stone"), ("light.Firewood", "firewood")):
        thing = admin.create(f"typeclasses.{typeclass}", key, plains)
        admin.py(f"{admin.obj(thing)}.move_to({me}, quiet=True)")
    assert "You start making a stone knife." in player.send("make knife")
    assert "You make a stone knife." in player.read(expect="You make a stone knife", timeout=30)
    assert "You start making a spear." in player.send("make spear")
    assert "You make a spear." in player.read(expect="You make a spear", timeout=60)

    admin.py(
        f"import world.creatures.wildlife as w; me.ndb.d = w.spawn({me}.location, 'deer', {me}, wary=False);"
        " me.ndb.d.abilities.set('perception', 0.0001)"
    )
    admin.py(f"{me}.set_skill_value('hunting', 3); {me}.abilities.set('agility', 5)")
    assert "You start stalking deer." in player.send("hunt deer")
    outcome = player.read(expect="deer", timeout=30)
    outcome += player.read(quiet=1)
    if "You bring down deer." not in outcome:
        assert "miss" in outcome
        pytest.skip("the one in twenty throw that misses")
    assert "You start butchering dead deer." in player.send("butcher dead deer")
    assert "14 pieces of raw venison" in player.read(expect="raw venison", timeout=60)
    assert "deer hide" in player.send("look")
