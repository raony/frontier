"""Conditions the needs bring on: dehydration, starvation, exhaustion, lack of sleep.

Each is driven by how far a need has gone, as hypothermia is by core temperature,
and weakens abilities. Dehydration and starvation say how they feel; exhaustion and
lack of sleep are already told by the tiredness and sleep labels, so theirs are silent.
"""

from world.health import ConditionType, Stage, register

DEHYDRATION = register(
    ConditionType(
        key="dehydration",
        name="dehydration",
        cured="Your body feels right again; the water has done its work.",
        stages=(
            Stage(
                "mild",
                "Your mouth is dry and you feel sluggish.",
                onset="Your mouth is dry and you feel sluggish.",
                easing="Your mouth is less dry; you feel less sluggish.",
                effects={"abilities": {"endurance": 0.9, "strength": 0.95}},
            ),
            Stage(
                "moderate",
                "Your head pounds and every step is heavy.",
                onset="Your head starts to pound and your legs grow heavy.",
                easing="Your head stops spinning.",
                effects={"abilities": {"endurance": 0.7, "strength": 0.85, "perception": 0.9, "agility": 0.9}},
            ),
            Stage(
                "severe",
                "You are dizzy and confused; your heart races.",
                onset="The world swims; you can hardly think straight.",
                easing="You can think again, a little.",
                effects={
                    "abilities": {"endurance": 0.4, "strength": 0.6, "perception": 0.6, "agility": 0.6},
                    "stupor": 16,
                },
            ),
            Stage(
                "collapse",
                "You are dying of thirst.",
                onset="Your legs give way and everything goes dark.",
                effects={"unconscious": True},
            ),
        ),
    )
)

STARVATION = register(
    ConditionType(
        key="starvation",
        name="starvation",
        cured="Your strength has come back.",
        stages=(
            Stage(
                "weak",
                "You feel weak and light-headed from lack of food.",
                onset="You feel weak and light-headed; you need a proper meal.",
                easing="Some strength comes back to you.",
                effects={"abilities": {"strength": 0.9, "endurance": 0.9}},
            ),
            Stage(
                "gaunt",
                "You are gaunt; your clothes hang loose and you tire quickly.",
                onset="Your clothes hang loose; your body is eating itself.",
                easing="You look less gaunt.",
                effects={"abilities": {"strength": 0.75, "endurance": 0.75, "perception": 0.95}},
            ),
            Stage(
                "wasting",
                "You are wasting away; your limbs are thin and shaky.",
                onset="Your limbs shake; you are wasting away.",
                easing="Your limbs stop shaking.",
                effects={
                    "abilities": {"strength": 0.5, "endurance": 0.5, "agility": 0.8, "perception": 0.85},
                    "stupor": 8,
                },
            ),
            Stage(
                "dying",
                "You are starving to death.",
                onset="You can barely lift your head; you are starving to death.",
                effects={
                    "abilities": {"strength": 0.3, "endurance": 0.3, "agility": 0.6, "perception": 0.7},
                    "stupor": 20,
                },
            ),
        ),
    )
)

EXHAUSTION = register(
    ConditionType(
        key="exhaustion",
        name="exhaustion",
        stages=(
            Stage("worn", "", effects={"abilities": {"endurance": 0.9}}),
            Stage("spent", "", effects={"abilities": {"endurance": 0.8, "strength": 0.9, "agility": 0.9}}),
        ),
    )
)

SLEEP_LOSS = register(
    ConditionType(
        key="sleep loss",
        name="lack of sleep",
        stages=(
            Stage("drowsy", "", effects={"abilities": {"perception": 0.9, "agility": 0.95}}),
            Stage("groggy", "", effects={"abilities": {"perception": 0.8, "agility": 0.85, "endurance": 0.9}}),
            Stage(
                "stupefied",
                "",
                effects={"abilities": {"perception": 0.65, "agility": 0.7, "endurance": 0.8, "strength": 0.9}},
            ),
        ),
    )
)
