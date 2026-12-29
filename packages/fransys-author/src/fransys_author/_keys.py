"""Authoring keys: the scope's prefix plus segments the call chose, never a counter (0001)."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fransys_model.kernel import AuthoringKey


def scoped(prefix: AuthoringKey, *segments: str) -> AuthoringKey:
    """`prefix` followed by `segments`: the key of one record a scope writes directly."""
    return (*prefix, *segments)
