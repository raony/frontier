"""An axe, a tanned hide and a pair of mittens, over a real connection."""


def test_from_a_hide_to_mittens(player, admin, room):
    fire = admin.create("typeclasses.light.Campfire", "campfire", room)
    admin.py(f"{admin.obj(fire)}.kindle(360000)")
    for typeclass, key in (("hides.Hide", "hare skin"), ("tools.StoneKnife", "stone knife"), ("tools.Cord", "cord")):
        admin.create(f"typeclasses.{typeclass}", key, room)
    player.send("get stone knife")
    admin.py("import world.actions.action as t, world.health.accidents as h; t.TIME_SCALE = 0.005; h.SLIP_PER_HOUR = 0")
    try:
        assert "You start tanning hare skin." in player.send("tan hare skin")
        player.read(expect="You finish tanning", timeout=20)
        assert "You start making hide mittens." in player.send("make mittens")
        player.read(expect="You make hide mittens.", timeout=20)
        assert "hide mittens" in player.send("wear mittens")
        assert "There are no trees here" in player.send("chop wood")
    finally:
        admin.py("t.TIME_SCALE = 1.0; h.SLIP_PER_HOUR = 0.03")
