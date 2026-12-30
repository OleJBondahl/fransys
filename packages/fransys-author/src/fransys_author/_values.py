"""One converter per kind of value a user passes: each refuses a bad one where it is written."""

from decimal import Decimal, InvalidOperation

from .errors import AuthorError, AuthorTypeError

type ProfileNumber = int | Decimal  # a profile keyword: G or mm


def shown(value: object) -> str:
    """`value` by `repr` where that is the same in every run, else its type name."""
    return repr(value) if isinstance(value, str | int | float | None) else type(value).__name__


def instance(value: object, cls: type | tuple[type, ...], field: str, what: str) -> None:
    """Refuse a `value` that is no `cls`; `what` names it for the reader."""
    if not isinstance(value, cls):
        msg = f"{field} takes {what}, got {shown(value)}"
        raise AuthorTypeError(msg)


def number(value: object, field: str) -> Decimal:
    """`value` as a finite `Decimal`; a float is read through `str`, so 4.35 stays 4.35."""
    if isinstance(value, bool) or not isinstance(value, int | float | str | Decimal):
        msg = f"{field} is a number, not {shown(value)}"
        raise AuthorError(msg)
    try:
        found = Decimal(str(value))
    except InvalidOperation:
        found = Decimal("NaN")
    if not found.is_finite():
        msg = f"{field} {value!r} is not a number"
        raise AuthorError(msg)
    return found


def positive(value: object, field: str) -> Decimal:
    """`number` above 0."""
    found = number(value, field)
    if found <= 0:
        msg = f"{field} must be above 0, got {value}"
        raise AuthorError(msg)
    return found


def whole(value: object, field: str, least: int) -> None:
    """Refuse a `value` that is no int of at least `least`; a bool is no number."""
    if isinstance(value, bool) or not isinstance(value, int) or value < least:
        msg = f"{field} must be a whole number from {least}, got {value!r}"
        raise AuthorError(msg)


def text(value: object, field: str) -> None:
    """Refuse a `value` that is no text, or a blank one."""
    if not isinstance(value, str) or not value.strip():
        msg = f"{field} must not be empty, got {value!r}"
        raise AuthorError(msg)


def names(value: object, field: str) -> None:
    """Refuse a `value` that is no tuple or list of non-blank names; a str is refused."""
    if isinstance(value, str):
        msg = f"{field} takes a tuple of names, not the text {value!r}"
        raise AuthorError(msg)
    if not isinstance(value, tuple | list):
        msg = f"{field} takes a tuple of names, not {value!r}"
        raise AuthorError(msg)
    for name in value:
        text(name, f"a name in {field}")
