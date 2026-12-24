"""Whispering and shouting."""


def test_whisper_and_shout(make_player, admin):
    admin.py(
        "from world.geography.worldmap import seed_starter_map; from world.geography.places import ensure_area;"
        " from world.geography.lattice import Hex; seed_starter_map(); ensure_area(Hex(0, 0)); ensure_area(Hex(0, -1))"
    )
    area = lambda r: admin.eval(
        f"__import__('world.geography.places', fromlist=['x']).area_at("
        f"__import__('world.geography.lattice', fromlist=['x']).Hex(0, {r})).dbref"
    )
    here, north = area(0), area(-1)
    speaker, listener = make_player(here), make_player(here)
    assert "nobody close enough" in speaker.send("whisper psst")
    speaker.send(f"approach {listener.name}")
    listener.read(expect="come", timeout=30)
    speaker.read()
    assert 'You whisper to' in speaker.send("whisper psst")
    assert 'whispers, "psst"' in listener.read()
    far = make_player(north)
    assert 'You shout, "help"' in speaker.send("shout help")
    assert 'shouts, "help"' in listener.read()
    assert 'Someone shouts from the south, "help"' in far.read()
