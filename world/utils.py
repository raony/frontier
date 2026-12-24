import inflect

_INFLECT = inflect.engine()


def null_func(*args, **kwargs):
    pass

class DisplayNameWrapper:
    """Fixes the get_display_name kwargs used when a message names `obj`.

    `article=True` prefixes an indefinite article ('a stick ░'). Command
    narration does not re-wrap objects that are already wrapped.
    """

    is_display_wrapper = True

    def __init__(self, obj, article=False, capitalize=False, **kwargs):
        self.obj = obj
        self.article = article
        self.capitalize = capitalize
        self.kwargs = kwargs

    def get_display_name(self, looker, **kwargs):
        name = self.obj.get_display_name(looker, **{**kwargs, **self.kwargs})
        if self.article:
            name = with_article(name, self.obj)
        if self.capitalize:
            name = name[:1].upper() + name[1:]
        return name

    def __str__(self):
        return self.obj.get_display_name(None, **self.kwargs)

    def __eq__(self, other):
        """Compare equal to the wrapped object, so $you(key) still recognizes the receiver."""
        if isinstance(other, DisplayNameWrapper):
            return other.obj == self.obj
        return other == self.obj

    def __hash__(self):
        return hash(self.obj)


class Possessive:
    """Renders as 'your' to `owner` and as the owner's possessive pronoun to others.

    Use it in msg_contents mappings: "$You() $conj(raise) $obj(own) hand."
    With `named`, others read the owner's name: "at Bob's feet".
    """

    is_display_wrapper = True

    def __init__(self, owner, named=False):
        self.owner = owner
        self.named = named

    def get_display_name(self, looker, **kwargs):
        if looker == self.owner:
            return "your"
        if self.named:
            return f"{self.owner.get_display_name(looker, command_narration=True)}'s"
        return getattr(self.owner, "possessive_pronoun", None) or "its"



def is_pair(obj) -> bool:
    """Plural-only nouns sold in pairs: boots, trousers, saddlebags."""
    return bool(obj is not None and (getattr(obj, "pair", False) or obj.tags.has("pair", category="grammar")))


def is_plural(obj) -> bool:
    """Plural-only heaps: berries, nuts, coins."""
    return bool(obj is not None and obj.tags.has("plural", category="grammar"))


def with_article(name: str, obj=None) -> str:
    """'stick' -> 'a stick', 'apple' -> 'an apple', 'boots' -> 'a pair of boots', 'berries' -> 'some berries'."""
    if is_pair(obj):
        return f"a pair of {name}"
    if is_plural(obj):
        return f"some {name}"
    return _INFLECT.an(name)


def a(obj) -> DisplayNameWrapper:
    """`obj` named with its article in a message: 'a stone', 'some berries'."""
    return DisplayNameWrapper(obj, article=True, command_narration=True)


def narrate(actor, text: str, **mapping) -> None:
    """Tell the room what `actor` does, naming things plainly (no weight or state)."""
    if not actor.location:
        return
    named = {key: DisplayNameWrapper(obj, command_narration=True) for key, obj in mapping.items()}
    actor.location.msg_contents(text, from_obj=actor, mapping=named)
