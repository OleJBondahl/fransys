"""The one door from a written name to a `Level`: scope names, item tags and unit tags."""

from fransys_model.refdef import Aspect, Level, level_of

from .errors import AuthorError


def written_level(what: str, aspect: Aspect, text: str) -> Level:
    """The `Level` a written name is: a code like `C1` or a plain label; any other spelling is an `AuthorError`.

    The name is the designation segment, so `C01` is the code `C1` and prints so; refdef refuses the rest.
    """
    try:
        return level_of(aspect, text)
    except TypeError:
        msg = (
            f"{what} {text!r} is not a designation segment: write a plain label or a code like C1 in upper case, "
            f'without "=", "+", "-", "." or outer spaces'
        )
        raise AuthorError(msg) from None
