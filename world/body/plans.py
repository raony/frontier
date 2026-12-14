"""Registry of body plans. Add new creature anatomies here."""

from __future__ import annotations

from .parts import EAT, GRASP, HEAR, SEE, WALK, BodyPart, BodyPlan

HUMANOID = BodyPlan(
    key="humanoid",
    parts=(
        BodyPart("torso", wear_slots=("torso", "waist", "back"), vital=True),
        BodyPart("head", attached_to="torso", wear_slots=("head",), vital=True),
        BodyPart("left eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("right eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("left ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("right ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("mouth", attached_to="head", capabilities=frozenset({EAT})),
        BodyPart("left arm", attached_to="torso", wear_slots=("left arm",)),
        BodyPart("right arm", attached_to="torso", wear_slots=("right arm",)),
        BodyPart("left hand", attached_to="left arm", capabilities=frozenset({GRASP}), wear_slots=("left hand",)),
        BodyPart("right hand", attached_to="right arm", capabilities=frozenset({GRASP}), wear_slots=("right hand",)),
        BodyPart("left leg", attached_to="torso", capabilities=frozenset({WALK}), wear_slots=("left leg",)),
        BodyPart("right leg", attached_to="torso", capabilities=frozenset({WALK}), wear_slots=("right leg",)),
        BodyPart("left foot", attached_to="left leg", capabilities=frozenset({WALK}), wear_slots=("left foot",)),
        BodyPart("right foot", attached_to="right leg", capabilities=frozenset({WALK}), wear_slots=("right foot",)),
    ),
    wear_locations={
        "head": ("head",),
        "body": ("torso",),
        "waist": ("waist",),
        "back": ("back",),
        "legs": ("left leg", "right leg"),
        "hands": ("left hand", "right hand"),
        "feet": ("left foot", "right foot"),
    },
)

QUADRUPED = BodyPlan(
    key="quadruped",
    parts=(
        BodyPart("torso", wear_slots=("back",), vital=True),
        BodyPart("head", attached_to="torso", wear_slots=("neck",), vital=True),
        BodyPart("left eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("right eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("left ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("right ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("mouth", attached_to="head", capabilities=frozenset({GRASP, EAT})),
        BodyPart("left foreleg", attached_to="torso", capabilities=frozenset({WALK})),
        BodyPart("right foreleg", attached_to="torso", capabilities=frozenset({WALK})),
        BodyPart("left hind leg", attached_to="torso", capabilities=frozenset({WALK})),
        BodyPart("right hind leg", attached_to="torso", capabilities=frozenset({WALK})),
    ),
    wear_locations={"neck": ("neck",), "back": ("back",)},
)

EQUINE = BodyPlan(
    key="equine",
    parts=(
        BodyPart("torso", wear_slots=("back",), vital=True),
        BodyPart("head", attached_to="torso", wear_slots=("neck", "muzzle"), vital=True),
        BodyPart("left eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("right eye", attached_to="head", capabilities=frozenset({SEE})),
        BodyPart("left ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("right ear", attached_to="head", capabilities=frozenset({HEAR})),
        BodyPart("mouth", attached_to="head", capabilities=frozenset({EAT})),
        BodyPart("left foreleg", attached_to="torso", capabilities=frozenset({WALK})),
        BodyPart("right foreleg", attached_to="torso", capabilities=frozenset({WALK})),
        BodyPart("left hind leg", attached_to="torso", capabilities=frozenset({WALK})),
        BodyPart("right hind leg", attached_to="torso", capabilities=frozenset({WALK})),
    ),
    wear_locations={"neck": ("neck",), "back": ("back",), "muzzle": ("muzzle",)},
)

BODY_PLANS: dict[str, BodyPlan] = {plan.key: plan for plan in (HUMANOID, QUADRUPED, EQUINE)}


def get_plan(key: str) -> BodyPlan:
    try:
        return BODY_PLANS[key]
    except KeyError:
        raise ValueError(f"Unknown body plan '{key}'.") from None
