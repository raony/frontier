"""Base command class for the game's commands (see docs/command-patterns.md)."""

from evennia.commands.default.muxcommand import MuxCommand

from world.geography import proximity
from world.living.perception import MsgObj
from world.utils import DisplayNameWrapper


class Command(MuxCommand):
    """
    Base command (you may see this if a child command had no help text defined).

    The class docstring becomes the command's help entry, so document every
    command in its own docstring.
    """

    def get_display_name(self, obj):
        return obj.get_display_name(self.caller, command_narration=True)

    def within_reach(self, *objs) -> bool:
        """True if the caller can touch every one of `objs`; otherwise say which is too far."""
        for obj in objs:
            if obj is not None and not proximity.together(self.caller, obj):
                name = self.get_display_name(obj)
                self.caller.msg(f"{name[0].upper()}{name[1:]} is too far away. Approach it first.")
                return False
        return True

    def send_room_message(self, msg_content, mapping=None, sound=None):
        """Narrate an action to everyone in the caller's location.

        Objects in `mapping` are named as in command narration (no weight or
        state suffixes) unless they are already wrapped. With `sound`, those
        who cannot see get the sound instead.
        """
        kwargs = {"from_obj": self.caller}

        if mapping:
            kwargs["mapping"] = {
                key: (
                    DisplayNameWrapper(obj, command_narration=True)
                    if hasattr(obj, "get_display_name") and not getattr(obj, "is_display_wrapper", False)
                    else obj
                )
                for key, obj in mapping.items()
            }

        if sound:
            kwargs["msg_obj"] = MsgObj(visual=msg_content, sound=sound).to_dict()

        self.caller.location.msg_contents(msg_content, **kwargs)
