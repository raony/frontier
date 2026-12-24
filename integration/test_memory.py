"""Snares left in the land and found again."""


def test_a_snare_is_set_remembered_and_checked(make_player, admin):
    admin.py(
        "from world.geography.worldmap import seed_starter_map; from world.geography.places import ensure_area;"
        " from world.geography.lattice import Hex; seed_starter_map(); ensure_area(Hex(0, 0)); ensure_area(Hex(0, -1))"
    )
    admin.run("@setdatetime 1-6-1 10:00", expect="It is now")
    area = lambda r: admin.eval(
        f"__import__('world.geography.places', fromlist=['x']).area_at("
        f"__import__('world.geography.lattice', fromlist=['x']).Hex(0, {r})).dbref"
    )
    here, north = area(0), area(-1)
    player = make_player(here)
    me = admin.obj(player.dbref)
    admin.py("import world.actions.action as a; a.TIME_SCALE = 0.02")
    try:
        cord = admin.create("typeclasses.tools.Cord", "cord", here)
        admin.py(f"{admin.obj(cord)}.move_to({me}, quiet=True)")
        player.send("make snare")
        assert "You make a snare." in player.read(expect="You make a snare", timeout=30)
        player.send("set snare")
        assert "You set snare." in player.read(expect="You set snare", timeout=30)
        admin.teleport(player.dbref, north)
        admin.teleport(player.dbref, here)
        assert "snare ░ (set)" in player.send("look")
        assert "too far away" in player.send("check snares")
        player.send("approach snare")
        player.read(expect="come up to", timeout=30)
        assert "snare" in player.send("check snares")
    finally:
        admin.py("import world.actions.action as a; a.TIME_SCALE = 1.0")
