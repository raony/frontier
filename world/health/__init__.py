"""Health as a set of conditions on the body or its parts, not hit points."""

from .conditions import BODY, CONDITIONS, PART, ConditionType, Stage, get_condition, register
from .handler import HealthHandler, HealthMixin
from .illness import IllnessHandler, IllnessMixin
from .injuries import InjuryHandler, InjuryMixin

__all__ = [
    "BODY",
    "CONDITIONS",
    "PART",
    "ConditionType",
    "HealthHandler",
    "HealthMixin",
    "IllnessHandler",
    "IllnessMixin",
    "InjuryHandler",
    "InjuryMixin",
    "Stage",
    "get_condition",
    "register",
]
