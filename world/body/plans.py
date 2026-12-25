"""Registry of body plans. Add new creature anatomies here."""

from __future__ import annotations

from .parts import EAT, GRASP, HEAR, SEE, WALK, BodyPart, BodyPlan

HUMANOID = BodyPlan(
    key="humanoid",
    parts=(
        BodyPart("torso", wear_slots=("torso", "waist", "back", "shoulders"), vital=True, area=0.39),
        BodyPart("head", attached_to="torso", wear_slots=("head",), vital=True, area=0.09),
        BodyPart("left eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("right eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("left ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("right ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("mouth", attached_to="head", capabilities=frozenset({EAT})),
        BodyPart("left arm", attached_to="torso", wear_slots=("left arm",), area=0.07),
        BodyPart("right arm", attached_to="torso", wear_slots=("right arm",), area=0.07),
        BodyPart("left hand", attached_to="left arm", capabilities=frozenset({GRASP}), wear_slots=("left hand",), area=0.02),
        BodyPart("right hand", attached_to="right arm", capabilities=frozenset({GRASP}), wear_slots=("right hand",), area=0.02),
        BodyPart("left leg", attached_to="torso", capabilities=frozenset({WALK}), wear_slots=("left leg",), area=0.14),
        BodyPart("right leg", attached_to="torso", capabilities=frozenset({WALK}), wear_slots=("right leg",), area=0.14),
        BodyPart("left foot", attached_to="left leg", capabilities=frozenset({WALK}), wear_slots=("left foot",), area=0.03),
        BodyPart("right foot", attached_to="right leg", capabilities=frozenset({WALK}), wear_slots=("right foot",), area=0.03),
    ),
    wear_locations={
        "head": ("head",),
        "body": ("torso",),
        "waist": ("waist",),
        "back": ("back",),
        "shoulders": ("shoulders",),
        "upper body": ("torso", "left arm", "right arm"),
        "legs": ("left leg", "right leg"),
        "hands": ("left hand", "right hand"),
        "feet": ("left foot", "right foot"),
    },
)

QUADRUPED = BodyPlan(
    key="quadruped",
    parts=(
        BodyPart("torso", wear_slots=("back", "shoulders"), vital=True, area=0.5),
        BodyPart("head", attached_to="torso", wear_slots=("neck",), vital=True, area=0.1),
        BodyPart("left eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("right eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("left ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("right ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("mouth", attached_to="head", capabilities=frozenset({GRASP, EAT})),
        BodyPart("left foreleg", attached_to="torso", capabilities=frozenset({WALK}), area=0.1),
        BodyPart("right foreleg", attached_to="torso", capabilities=frozenset({WALK}), area=0.1),
        BodyPart("left hind leg", attached_to="torso", capabilities=frozenset({WALK}), area=0.1),
        BodyPart("right hind leg", attached_to="torso", capabilities=frozenset({WALK}), area=0.1),
    ),
    wear_locations={"neck": ("neck",), "back": ("back",), "shoulders": ("shoulders",)},
)

EQUINE = BodyPlan(
    key="equine",
    parts=(
        BodyPart("torso", wear_slots=("back", "shoulders"), vital=True, area=0.5),
        BodyPart("head", attached_to="torso", wear_slots=("neck", "muzzle"), vital=True, area=0.1),
        BodyPart("left eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("right eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("left ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("right ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("mouth", attached_to="head", capabilities=frozenset({EAT})),
        BodyPart("left foreleg", attached_to="torso", capabilities=frozenset({WALK}), area=0.1),
        BodyPart("right foreleg", attached_to="torso", capabilities=frozenset({WALK}), area=0.1),
        BodyPart("left hind leg", attached_to="torso", capabilities=frozenset({WALK}), area=0.1),
        BodyPart("right hind leg", attached_to="torso", capabilities=frozenset({WALK}), area=0.1),
    ),
    wear_locations={"neck": ("neck",), "back": ("back",), "shoulders": ("shoulders",), "muzzle": ("muzzle",)},
)

BODY_PLANS: dict[str, BodyPlan] = {plan.key: plan for plan in (HUMANOID, QUADRUPED, EQUINE)}


def get_plan(key: str) -> BodyPlan:
    try:
        return BODY_PLANS[key]
    except KeyError:
        raise ValueError(f"Unknown body plan '{key}'.") from None
