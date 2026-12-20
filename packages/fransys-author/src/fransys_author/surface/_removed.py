"""`refuse`: the error for a missing attribute of `fr`, Design, Detail, Layout, Fn or TerminalBlock."""

from typing import Final, NoReturn

from fransys_author.errors import AuthorAttributeError


def refuse(owner: str, name: str, hint: str | None = None) -> NoReturn:
    """Raise the AuthorAttributeError for a missing attribute `name` of `owner`.

    Private names (`_x`) raise it too, so copy and pickle probes see an AttributeError.
    `hint` is the call that replaces `name`, printed after the message.
    Does not return: it always raises.
    """
    msg = f"{owner!r} has no attribute {name!r}" + ("" if hint is None else f": {hint}")
    raise AuthorAttributeError(msg)


#: The `fr.` call that replaced each `d.` method, by the object that used to have it.
MOVED: Final = {
    "Design": {
        "series": "fr.series(a, b, ...)",
        "parallel": "fr.parallel(a, b, ...)",
        "poles": "fr.series(qa.element.pole(k), co.make, m1.motor.pole(k)) per pole",
        "mate": "fr.mate(plug, socket)",
        "earth": "fr.earth(pin, ...)",
        "pair": "fr.pair(a, cable, b)",
    },
    "Layout": {"order": "fr.layout.order(group, group, ...)"},
}


def refuse_moved(owner: str, name: str) -> NoReturn:
    """Raise `refuse` for `name` of `owner`; a moved verb names its `fr.` call."""
    call = MOVED.get(owner, {}).get(name)
    refuse(owner, name, None if call is None else f"use {call}")
