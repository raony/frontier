def null_func(*args, **kwargs):
    pass

class DisplayNameWrapper:
    def __init__(self, obj, **kwargs):
        self.obj = obj
        self.kwargs = kwargs

    def get_display_name(self, looker, **kwargs):
        return self.obj.get_display_name(looker, **{**self.kwargs, **kwargs})


class Possessive:
    """Renders as 'your' to `owner` and as the owner's possessive pronoun to others.

    Use it in msg_contents mappings: "$You() $conj(raise) $obj(own) hand."
    """

    def __init__(self, owner):
        self.owner = owner

    def get_display_name(self, looker, **kwargs):
        if looker == self.owner:
            return "your"
        return getattr(self.owner, "possessive_pronoun", None) or "its"
