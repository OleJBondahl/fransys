"""The list question pdf asks of a page kind, read from `derive.page_preset` (pdf-0052)."""

from typing import TYPE_CHECKING

from fransys_model.derive import page_preset

if TYPE_CHECKING:
    from fransys_model.vocab import PageKind

__all__ = ["list_pages"]


def list_pages(pages: tuple[PageKind, ...]) -> tuple[PageKind, ...]:
    """The list kinds of `pages` (those with a `ListKey`), in `pages` order."""
    return tuple(kind for kind in pages if page_preset(kind).list_key is not None)
