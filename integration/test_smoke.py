"""Smoke tests: the server boots and a player can log in and look around."""


def test_player_sees_lit_room(player):
    output = player.send("look")
    assert "Room test_player_sees_lit_room" in output


def test_status_shows_survival_labels(player):
    output = player.send("status")
    assert "Hunger: sated" in output
    assert "Thirst: quenched" in output
    assert "Tiredness: fresh" in output
    assert "Sleep: rested" in output
