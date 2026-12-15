"""Being close to people and things out in a wide area."""

import pytest

FAST = "import world.actions.action as t; t.TIME_SCALE = 0.02"
NORMAL = "import world.actions.action as t; t.TIME_SCALE = 1.0"


@pytest.fixture
def outdoors(admin):
    admin.run("@worldmap")
    start = admin.eval("__import__('world.geography.places', fromlist=['x']).area_at(__import__('world.geography.lattice', fromlist=['x']).Hex(0, 0)).dbref")
    admin.py(FAST)
    yield start
    admin.py(NORMAL)


def test_meeting_someone_out_in_the_open(player, make_player, admin, outdoors):
    other = make_player(outdoors)
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    other_name = admin.eval(f"{admin.obj(other.dbref)}.key")
    player_name = admin.eval(f"{admin.obj(player.dbref)}.key")
    stick = admin.create("typeclasses.objects.Item", "stick", player.dbref)

    assert "In the distance:" in player.send("look")
    player.send("drop stick")
    assert "drops a stick" in other.read()
    assert "stick" in player.send("look")
    seen = other.send("look")
    assert "stick" not in seen and "together" not in seen

    player.send("get stick")
    assert "too far away" in player.send(f"give stick to {other_name}")
    assert "You head toward" in player.send(f"approach {other_name}")
    player.read(expect="You come up to", timeout=15)
    assert "Here with you:" in player.send("look")
    assert "You give" in player.send(f"give stick to {other_name}")
    assert "You step away." in player.send("step away")
    assert player_name in other.send("look")


def test_throwing_something_and_going_after_it(player, admin, outdoors):
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    admin.create("typeclasses.objects.Item", "stick", player.dbref)
    player.send("throw stick")
    assert "stick" in player.send("look")
    assert "too far away" in player.send("get stick")
    assert "You head toward" in player.send("approach stick")
    player.read(expect="You come up to", timeout=15)
    assert "You pick up" in player.send("get stick")


def test_searching_for_something_lost(player, admin, outdoors):
    admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)}, quiet=True)")
    admin.py("import world.geography.search as s; s.OPEN_LAND_CHANCE = 1.0")
    try:
        admin.create("typeclasses.objects.Item", "stick", player.dbref)
        player.send("throw stick")
        player.send("forage")
        player.send("stop")
        assert "You don't see stick." in player.send("get stick")
        assert "You start searching the area for stick." in player.send("search for stick")
        player.read(expect="You find", timeout=15)
        assert "You pick up" in player.send("get stick")
    finally:
        admin.py("import world.geography.search as s; s.OPEN_LAND_CHANCE = 0.5")


def test_a_hare_bolts_when_someone_comes_and_can_be_spotted_again(player, admin, outdoors):
    hare = admin.create("world.creatures.animals.Hare", "hare", outdoors)
    admin.py(f"h = {admin.obj(hare)}; h.alertness = 2.0; h.elusiveness = 1.0")
    admin.py("import world.geography.search as s; s.OPEN_LAND_CHANCE = 1.0")
    admin.py("import world.creatures.behavior as b; b.MAX_SLIP = 1.0")
    try:
        admin.py(f"{admin.obj(player.dbref)}.move_to({admin.obj(outdoors)})")
        seen = player.read(expect="You lose sight of hare", timeout=15)
        assert "bolts away!" in seen
        assert "hare" not in player.send("look").split("Exits")[-1]
        admin.py(f"{admin.obj(hare)}.elusiveness = 0.0; {admin.obj(hare)}.alertness = 0.0")
        player.send("search for hare")
        assert "You spot hare again." in player.read(expect="You spot hare again", timeout=15)
        assert "hare" in player.send("look")
    finally:
        admin.py("import world.geography.search as s; s.OPEN_LAND_CHANCE = 0.5")
        admin.py("import world.creatures.behavior as b; b.MAX_SLIP = 0.95")
