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


class Possessive:
    """Renders as 'your' to `owner` and as the owner's possessive pronoun to others.

    Use it in msg_contents mappings: "$You() $conj(raise) $obj(own) hand."
    """

    is_display_wrapper = True

    def __init__(self, owner):
        self.owner = owner

    def get_display_name(self, looker, **kwargs):
        if looker == self.owner:
            return "your"
        return getattr(self.owner, "possessive_pronoun", None) or "its"



def is_pair(obj) -> bool:
    """Plural-only nouns sold in pairs: boots, trousers, saddlebags."""
    return bool(obj is not None and (getattr(obj, "pair", False) or obj.tags.has("pair", category="grammar")))


def with_article(name: str, obj=None) -> str:
    """'stick' -> 'a stick', 'apple' -> 'an apple', 'boots' -> 'a pair of boots'."""
    if is_pair(obj):
        return f"a pair of {name}"
    return _INFLECT.an(name)
