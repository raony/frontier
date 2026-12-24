"""What each kind of food is like: how long it keeps, whether it is safe raw, what cooking does.

`keeps_days` is how long it stays good at 15 C (None for good); warmth speeds spoiling up,
twice as fast every ten degrees, and frost all but stops it. `raw_risk` is the chance that
eating 300 kcal of it raw makes you sick. `cooked` multiplies what the body gets out of it
once cooked (None: it isn't cooked); drying meat makes it light and lasting.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FoodKind:
    keeps_days: float | None = None
    raw_risk: float = 0.0
    cooked: float | None = None
    meat: bool = False


PLAIN = FoodKind()

KINDS: dict[str, FoodKind] = {
    "raw hare meat": FoodKind(1.5, 0.06, 1.2, meat=True),
    "raw venison": FoodKind(2, 0.05, 1.2, meat=True),
    "raw boar meat": FoodKind(2, 0.12, 1.2, meat=True),
    "raw wolf meat": FoodKind(2, 0.15, 1.2, meat=True),
    "raw bear meat": FoodKind(2, 0.15, 1.2, meat=True),
    "mussels": FoodKind(1, 0.12, 1.2),
    "bird eggs": FoodKind(14, 0.02, 1.3),
    "mushrooms": FoodKind(3, 0.04, 1.5),
    "cattail roots": FoodKind(30, 0.01, 1.8),
    "burdock roots": FoodKind(40, 0.0, 1.5),
    "wild onions": FoodKind(30, 0.0, 1.3),
    "wild garlic": FoodKind(6, 0.0, 1.3),
    "wild greens": FoodKind(2, 0.0, 1.3),
    "sorrel leaves": FoodKind(2),
    "wild berries": FoodKind(5),
    "rose hips": FoodKind(20),
}

RAW, COOKED, DRIED, BURNT = "raw", "cooked", "dried", "burnt"
COOKED_KEEPS_DAYS = 4.0
DRIED_KEEPS_DAYS = 120.0
BURNT_KEEPS = 0.6
DRIED_WEIGHT = 0.35
GOING_BAD = 0.6
BAD_RISK = 0.12
ROTTEN_RISK = 0.6
PORTION_KCAL = 300.0


def kind_named(name: str) -> FoodKind:
    return KINDS.get(name, PLAIN)


def prepared_name(name: str, state: str) -> str:
    """'raw venison' roasted is 'roasted venison'."""
    word = {COOKED: "boiled" if name == "bird eggs" else "roasted", DRIED: "dried", BURNT: "burnt"}[state]
    return f"{word} {name.removeprefix('raw ')}"


def spoiling_speed(celsius: float) -> float:
    """How fast food goes off in this air next to 15 C."""
    return 0.03 if celsius < 0 else 2 ** ((celsius - 15) / 10)
