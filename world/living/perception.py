from evennia.utils.utils import lazy_property

from world.light import light_level
from world.utils import null_func

CATEGORY = "vision"


class MsgObj(object):
    def __init__(self, visual=None, sound=None):
        self.visual = visual
        self.sound = sound

    def to_dict(self):
        return {
            "visual": self.visual,
            "sound": self.sound,
        }

    def has_visual(self):
        return self.visual is not None

    def has_sound(self):
        return self.sound is not None

    def __str__(self):
        return self.visual

    @classmethod
    def from_dict(cls, data):
        return cls(data["visual"], data["sound"])


class VisionManager:
    """Whether a creature can see: working eyes and enough light where it stands."""

    def __init__(self, obj):
        self.obj = obj

    @property
    def light_threshold(self):
        return self.obj.attributes.get("light_threshold", default=20, category=CATEGORY)

    @light_threshold.setter
    def light_threshold(self, value):
        self.obj.attributes.add("light_threshold", value, category=CATEGORY)

    @property
    def disabled(self):
        return self.obj.attributes.get("vision_disabled", default=False, category=CATEGORY)

    @property
    def blind(self) -> bool:
        body = getattr(self.obj, "body", None)
        return self.disabled or (body is not None and not body.can("see"))

    @property
    def can_hear(self) -> bool:
        body = getattr(self.obj, "body", None)
        return not self.disabled and (body is None or body.can("hear"))

    @property
    def can_see(self):
        if self.blind:
            return False
        return light_level(self.obj.location) >= self.light_threshold

    def can_receive_message(self, msg_obj: MsgObj):
        if msg_obj.has_visual():
            return self.can_see
        return True

    def disable(self):
        self.obj.attributes.add("vision_disabled", True, category=CATEGORY)

    def enable(self):
        self.obj.attributes.add("vision_disabled", False, category=CATEGORY)

class PerceptionMixin:
    @lazy_property
    def vision(self):
        return VisionManager(self)

    def die(self):
        getattr(super(), "die", null_func)()
        self.vision.disable()

    def revive(self):
        getattr(super(), "revive", null_func)()
        self.vision.enable()

    @property
    def is_aware(self) -> bool:
        """Awake and conscious: asleep or out cold you notice nothing around you."""
        return not (getattr(self, "is_asleep", False) or getattr(self, "is_unconscious", False))

    def msg(self, text=None, from_obj=None, **kwargs):
        if from_obj is not None and from_obj is not self and not self.is_aware:
            return None
        raw_msg_obj = kwargs.pop("msg_obj", None)
        if raw_msg_obj:
            msg_obj = MsgObj.from_dict(raw_msg_obj)
            if from_obj is not self and not self.vision.can_receive_message(msg_obj):
                if not self.vision.can_hear or not msg_obj.has_sound():
                    return None
                text = msg_obj.sound
        return super().msg(text, from_obj, **kwargs)

    def at_look(self, target, **kwargs):
        if not self.is_aware:
            return "You see nothing; you are not awake."
        if self.vision.blind:
            return "You can't see anything."
        if not self.vision.can_see:
            return "It's too dark to see anything."

        return super().at_look(target, **kwargs)
