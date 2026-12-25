"""Hiding from others, the map builders draw, and a journey that stops at a cave."""

import pytest


@pytest.fixture
def oak(admin):
    admin.run("@worldmap", expect="The world map has 91 regions")
    admin.run("@setdatetime 1-6-1 10:00", expect="It is now")
    admin.py("import world.actions.action as a; a.TIME_SCALE = 0.005")
    yield admin.eval("__import__('world.geography.places', fromlist=['x']).starting_area().dbref")
    admin.py("import world.actions.action as a; a.TIME_SCALE = 1.0")


def test_builders_see_and_draw_the_map(admin, oak):
    assert "Region 0,0: plains, a lone oak on a low rise." in admin.run("@region 0,0", expect="Region 0,0")
    assert "Region 5,0 is now forest, a red pine." in admin.run("@region 5,0 = forest, a red pine", expect="Region 5,0")
    assert "~" in admin.run("@region", expect="~")


def test_hide_from_someone(make_player, admin, oak):
    hider, seeker = make_player(oak), make_player(oak)
    name = admin.eval(f"{admin.obj(hider.dbref)}.key")
    assert name in seeker.send("look")
    admin.py(f"{admin.obj(hider.dbref)}.set_skill_value('stealth', 3); {admin.obj(seeker.dbref)}.abilities.set('perception', 0.001)")
    assert "You look for cover." in hider.send("hide")
    hider.read(expect="You lie low, out of sight.", timeout=15)
    seeker.read()
    assert name not in seeker.send("look")
    hider.send("say hello")
    assert name in seeker.send("look")


def test_a_cave_stops_a_journey(make_player, admin, oak):
    player = make_player(oak)
    admin.py(
        "from world.geography.places import ensure_area, add_local_place, starting_area; from world.geography.lattice import Hex;"
        " from world.geography.biomes import get_biome; n = ensure_area(starting_area().cell + Hex(0, -1));"
        " [w.delete() for w in n.exits if not hasattr(w.destination, 'cell')];"
        " add_local_place(n, get_biome('mountains').places[0], 'a cave', 'Dark.')"
    )
    try:
        player.send("travel north")
        assert "You come upon a cave and stop to look." in player.read(expect="come upon", timeout=20)
        assert "go back to travelling" in player.send("travel on")
    finally:
        admin.py(
            "from world.geography.places import LocalPlace; [place.delete() for place in LocalPlace.objects.all_family()"
            " if place.kind_key in ('cave', 'passage', 'chamber')]"
        )
