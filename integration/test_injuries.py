"""Bleeding from a deep cut, and tending it, over a real connection."""


def test_treat_a_deep_cut(player, admin, room):
    me = admin.obj(player.dbref)
    admin.py("import world.actions.action as t; t.TIME_SCALE = 0.005")
    try:
        admin.py(f"{me}.injuries.hurt('cut', 0.8, 'left arm')")
        assert "Blood pours from your left arm!" in player.read(expect="Blood pours")
        assert "Blood is pouring from your left arm" in player.send("status")
        assert "You need" in player.send("treat")
        admin.create("typeclasses.objects.Shirt", "old shirt", room)
        player.send("make bandage")
        player.read(expect="You make 4 bandages", timeout=20)
        admin.create("world.physical.liquid.WaterSource", "spring", room)
        assert "You start tending a wound." in player.send("treat")
        told = player.read(expect="You wash the wound on your left arm", timeout=20)
        assert "You dress your left arm with" in told
        assert "pouring" not in player.send("status")
    finally:
        admin.py("import world.actions.action as t; t.TIME_SCALE = 1.0")


def test_others_see_and_treat_it(player, make_player, admin, room):
    friend = make_player(room)
    admin.py(f"{admin.obj(player.dbref)}.injuries.hurt('cut', 0.6, 'right leg')")
    name = admin.eval(f"{admin.obj(player.dbref)}.key")
    assert "is bleeding from the right leg" in friend.send(f"look {name}")
    admin.create("world.health.treatment.Bandage", "bandage", room)
    assert f"You start tending to {name}." in friend.send(f"treat {name}")
