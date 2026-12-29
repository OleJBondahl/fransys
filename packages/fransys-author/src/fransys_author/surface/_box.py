"""A device with no part: `d.device("Q8", None, external=True, terminals=(...))`."""

from typing import TYPE_CHECKING

from fransys_author._origin import caller_origin
from fransys_author._partless import box_records, check_partless
from fransys_author._values import names
from fransys_author.errors import AuthorError
from fransys_author.handles import _item_from_stamped

if TYPE_CHECKING:
    from fransys_author.design import Scope
    from fransys_author.handles import Item


def check_box(part: object, *, tag: str | None, external: bool, terminals: tuple[str, ...] | None) -> None:
    """Raise `AuthorError` unless `part` and `terminals` agree: `None` needs terminals, a part has its own."""
    if part is not None:
        if terminals is not None:
            msg = "terminals= is for a device with no part; a part names its own terminals"
            raise AuthorError(msg)
        return
    check_partless(tag, external=external, call="d.device")
    if terminals is None:
        msg = "a device with no part needs terminals=: the pin names its box draws"
        raise AuthorError(msg)
    names(terminals, "terminals=")


def with_box(scope: Scope, item: Item, terminals: tuple[str, ...]) -> Item:
    """`item` (part-less) with its one generic function and a port per pin, written to the draft."""
    records = box_records(item.id, item.key, terminals)
    scope._design._extend(records, caller_origin())
    return _item_from_stamped(item.key, records, scope._design, scope)
