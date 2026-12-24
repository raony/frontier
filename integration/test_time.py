"""The in-game clock: telling time, day and night, scheduled events."""

import re
import time



def current_clock(admin) -> str:
    return re.search(r"It is (Year .*?)\.", admin.run("@setdatetime", expect=r"It is Year")).group(1)


def test_time_outdoors_at_noon(player):
    assert "The sun stands high overhead." in player.send("time")


def test_time_indoors(make_player, admin):
    cellar = admin.dark_room("Cellar")
    player = make_player(cellar)
    assert "You can't see the sky from here." in player.send("time")


def test_night_falls_outdoors(player, clock):
    clock.run("@setdatetime 2-1-2 23:00", expect="It is now")
    assert "It's too dark to see anything." in player.send("look")
    dark = player.send("time")
    assert "The sun is below the horizon." in dark
    assert "There is no moon in the sky." in dark
    clock.run("@setdatetime 2-1-16 23:00", expect="It is now")
    assert "Room test_night_falls_outdoors" in player.send("look")
    assert "A full moon is up." in player.send("time")
    clock.set_time("12:00")
    assert "Room test_night_falls_outdoors" in player.send("look")


def test_settime_keeps_date_and_rejects_garbage(clock):
    clock.run("@setdatetime 3-5-7 10:00", expect="It is now")
    assert "Year 3, month 5, day 7, 21:30" in clock.set_time("21:30")
    assert "Time must be between" in clock.set_time("25:00")
    assert "Use HH:MM or HH:MM:SS." in clock.set_time("noon")


def test_clock_runs_six_times_faster_than_real_time(clock):
    clock.set_time("12:00:00")
    time.sleep(5)
    seconds = int(current_clock(clock)[-2:])
    assert 28 <= seconds <= 36


def test_sunrise_is_announced_outdoors(player, clock):
    clock.run("@setdatetime 1-1-1 12:00", expect="It is now")
    clock.set_time("05:59:54")
    assert "The sun rises from the eastern horizon." in player.read(expect="The sun rises", timeout=8)


def test_sunset_is_not_heard_indoors(make_player, clock):
    player = make_player(clock.dark_room("Cellar"))
    clock.set_time("17:59:54")
    time.sleep(5)
    assert "The sun sets" not in player.read(quiet=0.5)


def test_nightfall_is_announced_out_in_the_land_while_busy(player, clock):
    clock.run("@worldmap")
    start = clock.eval("__import__('world.geography.places', fromlist=['x']).area_at(__import__('world.geography.lattice', fromlist=['x']).Hex(0, 0)).dbref")
    clock.teleport(player.dbref, start)
    player.send("search for firewood")
    clock.run("@setdatetime 1-1-1 12:00", expect="It is now")
    clock.set_time("17:59:54")
    assert "The sun sets beyond" in player.read(expect="The sun sets", timeout=10)
    clock.set_time("19:35:54")
    assert "Night falls." in player.read(expect="Night falls", timeout=10)


def test_clock_survives_server_reload(mud_server, clock):
    clock.run("@setdatetime 7-8-9 10:00", expect="It is now")
    reload = mud_server.evennia("reload")
    assert reload.returncode == 0, reload.stdout + reload.stderr
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        time.sleep(1)
        output = clock.run("@setdatetime", quiet=0.5)
        if "It is Year" in output:
            break
    assert "Year 7, month 8, day 9, 10:0" in current_clock(clock)


def test_metabolism_ticks_with_time(player, admin):
    character = admin.obj(player.dbref)
    admin.py(f"{character}.metabolism = 100")
    admin.py(f"{character}.start_metabolism(interval=1)")
    before = float(admin.eval(f"{character}.thirst.value"))
    time.sleep(3.5)
    after = float(admin.eval(f"{character}.thirst.value"))
    ten_game_minutes = 80 / 6
    assert after >= before + ten_game_minutes * 2


def test_date_tells_the_day(player):
    assert "day of the" in player.send("date")
