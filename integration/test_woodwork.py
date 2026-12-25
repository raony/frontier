"""From standing trees to a spear, and a hut to sleep in, over a real connection."""

import pytest


@pytest.fixture
def woods(admin):
    admin.run("@worldmap", expect="The world map has 91 regions")
    admin.run("@setdatetime 1-6-1 10:00", expect="It is now")
    admin.py(
        "import world.actions.action as a, world.health.accidents as h; a.TIME_SCALE = 0.002; h.SLIP_PER_HOUR = 0"
    )
    yield admin.eval(
        "__import__('world.geography.places', fromlist=['x']).ensure_area(__import__('world.geography.lattice',"
        " fromlist=['x']).region_center(__import__('world.geography.lattice', fromlist=['x']).Hex(1, -1))).dbref"
    )
    admin.py("import world.actions.action as a, world.health.accidents as h; a.TIME_SCALE = 1.0; h.SLIP_PER_HOUR = 0.03")


def test_trees_poles_and_a_spear(make_player, admin, woods):
    player = make_player(woods)
    admin.py(f"{admin.obj(player.dbref)}.stop_metabolism(); {admin.obj(player.dbref)}.stop_wildlife()")
    assert "Growing here:" in player.send("trees")
    assert "You need something sharp to cut poles with." in player.send("cut poles")
    admin.create("typeclasses.tools.StoneAxe", "stone axe", player.dbref)
    assert "You start cutting poles." in player.send("cut poles")
    assert "You cut 3" in player.read(expect="You cut 3", timeout=20)
    assert "You start making a spear." in player.send("make spear")
    assert "spear." in player.read(expect="You make an? .*spear", timeout=20)
    assert "You start felling a tree." in player.send("fell tree")
    player.read(expect="into 3 logs", timeout=20)
    assert "You start splitting logs." in player.send("split log")
    player.read(expect="8 pieces of firewood", timeout=20)


def test_a_hut_to_go_into(make_player, admin, woods):
    player = make_player(woods)
    me = admin.obj(player.dbref)
    admin.py(f"{me}.stop_metabolism(); {me}.stop_wildlife()")
    assert "log cabin: 16 logs" in player.send("build")
    admin.create("typeclasses.tools.StoneKnife", "stone knife", player.dbref)
    assert "You need 8 poles (you have none)" in player.send("build hut")
    admin.py(
        "from evennia import create_object as co; from world.geography import proximity as px;"
        f" me_ = {me}; here = me_.location;"
        " things = [co('typeclasses.timber.Pole', key='pole', location=here) for _ in range(16)];"
        " [pole.set_wood('ash') for pole in things];"
        " things += [co('typeclasses.tools.Cord', key='cord', location=here) for _ in range(4)];"
        " things += [co('world.climate.shelter.Bedding', key='heap of dry grass', location=here) for _ in range(6)];"
        " px.join(things, me_)"
    )
    assert "You start building a hut." in player.send("build hut")
    built = player.read(expect="You finish building a hut", timeout=60)
    assert "A frame of bent poles stands here." in built
    inside = player.send("hut")
    assert "Bent poles tied with cord" in inside
    assert "Lone" not in player.send("out")
