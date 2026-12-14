"""Anatomy: body plans, parts and the capabilities they grant."""

from .handler import BodyHandler, BodyMixin
from .parts import EAT, GRASP, HEAR, SEE, WALK, BodyPart, BodyPlan
from .plans import BODY_PLANS, get_plan

__all__ = [
    "BODY_PLANS",
    "BodyHandler",
    "BodyMixin",
    "BodyPart",
    "BodyPlan",
    "EAT",
    "GRASP",
    "HEAR",
    "SEE",
    "WALK",
    "get_plan",
]
