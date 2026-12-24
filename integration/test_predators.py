"""A wolf that attacks someone out in the land, over a real connection."""

import pytest


@pytest.fixture
def plains(admin):
    admin.py(
        "from world.geography.worldmap import seed_starter_map; from world.geography.places import ensure_area;"
        " from world.geography.lattice import Hex; seed_starter_map(); ensure_area(Hex(0, 0))"
    )
    admin.run("@setdatetime 1-6-1 10:00", expect="It is now")
    admin.py("import world.actions.action as a; a.TIME_SCALE = 0.1")
    yield admin.eval(
        "__import__('world.geography.places', fromlist=['x']).area_at("
        "__import__('world.geography.lattice', fromlist=['x']).Hex(0, 0)).dbref"
    )
    admin.py("import world.actions.action as a; a.TIME_SCALE = 1.0")


def test_a_wolf_attacks_and_is_fought_off(make_player, admin, plains):
    player = make_player(plains)
    me = admin.obj(player.dbref)
    spear = admin.create("typeclasses.tools.Spear", "spear", plains)
    admin.py(f"{admin.obj(spear)}.move_to({me}, quiet=True); {me}.abilities.set('agility', 3)")
    admin.py(
        f"import world.creatures.predators as p; w = p.bring({me}.location, 'wolf', {me}, count=1);"
        " w.actions.current.attacking = True; w.actions.current.wait(60)"
    )
    assert "The wolf attacks!" in player.read(expect="The wolf attacks!", timeout=20)
    player.read(expect="wolf slips away|You kill the wolf", timeout=60)
    assert "wolf" not in player.send("look").replace("dead wolf", "")
