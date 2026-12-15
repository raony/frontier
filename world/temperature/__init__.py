"""Temperature: air temperature of places and the body heat of creatures."""

from .ambient import ambient_temperature, describe_air
from .thermal import NORMAL_CORE, ThermalHandler, ThermalMixin

__all__ = ["NORMAL_CORE", "ThermalHandler", "ThermalMixin", "ambient_temperature", "describe_air"]
