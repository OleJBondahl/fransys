"""Enum-valued arguments (`cls=`, `FunctionKind`, `Signal`): an unknown one errors."""

from enum import Enum

from .errors import AuthorError


def _word(member_: Enum) -> str:
    return member_.value if isinstance(member_.value, str) else member_.name.lower()


def member[E: Enum](cls: type[E], value: str | E, *, field: str) -> E:
    """`value` as a member of `cls`, given as the member or its word; an unknown one is an `AuthorError` listing the valid ones."""
    found = next((m for m in cls if m is value or _word(m) == value), None)
    if found is None:
        valid = ", ".join(_word(m) for m in cls)
        msg = f"{value!r} is not a valid {field}; valid: {valid}"
        raise AuthorError(msg)
    return found
