"""Hypothermia and hyperthermia, driven by core body temperature."""

from world.health import ConditionType, Stage, register

HYPOTHERMIA = register(
    ConditionType(
        key="hypothermia",
        name="hypothermia",
        cured="You feel warm through again.",
        stages=(
            Stage(
                "mild",
                "You are shivering.",
                onset="You start to shiver.",
                easing="Your shivering calms down.",
                effects={"per_hour": {"tiredness": 1.0, "hunger": 0.5}},
            ),
            Stage(
                "moderate",
                "You are shivering violently and your fingers are numb.",
                onset="Your shivering turns violent; your fingers go numb and clumsy.",
                easing="Feeling creeps back into your fingers.",
                effects={"per_hour": {"tiredness": 2.0, "hunger": 1.0}, "movement_factor": 1.5},
            ),
            Stage(
                "severe",
                "You are freezing to death.",
                onset="You stop shivering. A strange calm comes over you as everything goes dark.",
                effects={"unconscious": True},
            ),
            Stage("fatal", "", effects={"unconscious": True, "lethal": True}),
        ),
    )
)

HYPERTHERMIA = register(
    ConditionType(
        key="hyperthermia",
        name="hyperthermia",
        cured="You feel cool again.",
        stages=(
            Stage(
                "heat exhaustion",
                "You are sweating heavily and feel faint.",
                onset="Sweat pours off you and your head starts to pound.",
                easing="The pounding in your head eases.",
                effects={"per_hour": {"tiredness": 2.0, "thirst": 3.0}, "movement_factor": 1.3},
            ),
            Stage(
                "heat stroke",
                "You are burning up.",
                onset="Your skin turns hot and dry, the world spins, and you black out.",
                effects={"unconscious": True},
            ),
            Stage("fatal", "", effects={"unconscious": True, "lethal": True}),
        ),
    )
)
