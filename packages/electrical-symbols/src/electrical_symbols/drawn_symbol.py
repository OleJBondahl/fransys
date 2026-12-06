"""The symbol a drawn record names, built from the strings known after placement (es-0076)."""

import math
from typing import TYPE_CHECKING

from symdef import (
    Library,
    Orientation,
    Symbol,
    SymdefError,
    fitted_table,
    from_divisions,
    measure,
    translate,
)
from symdef import text_width as symdef_text_width

from electrical_symbols.box_ports import G_PER_MODULE, GENERIC_BOX_KEY, marking_slot
from electrical_symbols.generic_box import generic_box

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

__all__ = ["box_marking_widths", "drawn_slots", "drawn_symbol"]

_HEADS = ("contact-head", "contact-head-headed")
_HEADED = "contact-head-headed"
_ROW = "contact-row"
_TITLES = ("no", "nc")  # the head's two title slots, and each row's two cell slots


def box_marking_widths(library: Library, markings: Sequence[str]) -> tuple[int, ...]:
    """The width in G of each port's marking set 1 M high in the library font, rounded up.

    `generic_box` takes these as `marking_widths`; the layout and the placer both read them here.
    """
    widths = (symdef_text_width(library.font, text, 1.0) for text in markings)
    return tuple(math.ceil(round(width, 9) * G_PER_MODULE) for width in widths)


def _box(
    texts: Sequence[Sequence[str]],
    library: Library,
    offsets: Mapping[str, int],
    sides: Mapping[str, str],
    *,
    turn: bool,
) -> Symbol:
    """A generic box: one port per row, named by its first cell, its marking the second, at its offset (G) when given."""
    names = tuple(row[0] for row in texts)
    return generic_box(
        names,
        tuple(sides[n] for n in names) if sides else (),
        offsets=tuple(offsets[n] / G_PER_MODULE for n in names) if offsets else (),
        marking_widths=box_marking_widths(library, [row[1] for row in texts]),
        turn=turn,
    )


def _head_texts(key: str, head: Sequence[str]) -> dict[str, str]:
    """The head's slot strings: the two column titles, and the heading of the headed head."""
    found = dict(zip(_TITLES, head, strict=False))
    return {**found, "heading": head[2]} if key == _HEADED else found


def _table(key: str, texts: Sequence[Sequence[str]], library: Library) -> Symbol:
    """The fitted contact table with its keep-out's top-left at the origin.

    `texts[0]` is the head row: the NO and NC titles, then the heading for the headed head. Each
    further row is a NO cell and an NC cell, an empty cell leaving its column unset.
    """
    head, *rows = texts
    made = fitted_table(
        library.get(_ROW),
        "y",
        [{c: cell for c, cell in zip(_TITLES, row, strict=False) if cell} for row in rows],
        library,
        library.font.heights["body"] / library.grid.module_mm,
        port_format=library.port_format,
        head=library.get(key),
        head_texts=_head_texts(key, head),
    )
    corner = measure(made, Orientation.R0, library).keepout.min
    return translate(made, from_divisions(library.grid, -corner.x), from_divisions(library.grid, -corner.y))


def drawn_symbol(  # noqa: PLR0913 -- one keyword per fact of the box, `turn` the one R2069 adds
    key: str,
    texts: Sequence[Sequence[str]],
    *,
    library: Library,
    offsets: Mapping[str, int] | None = None,
    sides: Mapping[str, str] | None = None,
    turn: bool = False,
) -> Symbol:
    """The symbol of library `key` over `texts`, the rows of cell strings a drawn record holds.

    No texts: `library.get(key)`. The generic box key: a box with a port per row, named by the
    row's first cell and marked by its second. A contact head key: the fitted table, head row first, its keep-out's
    top-left at the origin. Any other key with texts is refused. `offsets` (port name to G) put a
    box's ports at those x; the body then ends one pitch past the last (model-0129). `sides` (port
    name to `n` or `s`) puts each box port on its side; none: the alternating sides. `turn` reads a
    box's markings bottom-up (PIN-MARK-PITCH).
    """
    if not texts:
        return library.get(key)
    if key == GENERIC_BOX_KEY:
        return _box(texts, library, offsets or {}, sides or {}, turn=turn)
    if key in _HEADS:
        return _table(key, texts, library)
    msg = f"symbol {key!r} takes no texts; its drawn record carries {len(texts)} rows"
    raise SymdefError(msg)


def drawn_slots(key: str, texts: Sequence[Sequence[str]]) -> dict[str, str]:
    """The string of each slot of `drawn_symbol(key, texts)` that holds text, by slot id.

    A box marks each port (`marking.<name>`, the row's second cell, `derive.port_marking`); a table sets its titles, its heading and, for row
    k from 1, `k.no` and `k.nc`. Empty texts, or a key that takes none, give no strings.
    """
    if not texts:
        return {}
    if key == GENERIC_BOX_KEY:
        return {marking_slot(name): marking for name, marking in texts}
    head, *rows = texts
    found = _head_texts(key, head)
    for k, row in enumerate(rows, 1):
        found.update({f"{k}.{c}": cell for c, cell in zip(_TITLES, row, strict=False) if cell})
    return found
