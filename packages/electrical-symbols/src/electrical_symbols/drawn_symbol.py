"""The symbol a drawn record names, built from the strings known after placement (es-0076)."""

import math
from typing import TYPE_CHECKING

from symdef import (
    Library,
    Symbol,
    SymdefError,
)
from symdef import text_width as symdef_text_width

from electrical_symbols.box_ports import G_PER_MODULE, GENERIC_BOX_KEY, is_connector_marking, marking_slot
from electrical_symbols.generic_box import generic_box, with_mating_ports

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

__all__ = ["box_marking_widths", "drawn_slots", "drawn_symbol"]


def box_marking_widths(library: Library, markings: Sequence[str]) -> tuple[int, ...]:
    """The width in G of each port's marking set 1 M high in the library font, rounded up.

    `generic_box` takes these by port name; the layout and the placer both read them here.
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
    box = generic_box(
        dict(zip(names, box_marking_widths(library, [row[1] for row in texts]), strict=True)),
        tuple(sides[n] for n in names) if sides else (),
        offsets=tuple(offsets[n] / G_PER_MODULE for n in names) if offsets else (),
        turn=turn,
        connectors=frozenset(row[0] for row in texts if is_connector_marking(row[1])),
    )
    return with_mating_ports(box, frozenset(n for n in names if f"{n}.mate" in sides))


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
    row's first cell and marked by its second. Any other key with texts is refused. `offsets` (port name to G) put a
    box's ports at those x; the body then ends one pitch past the last (model-0129). `sides` (port
    name to `n` or `s`) puts each box port on its side; none: the alternating sides. `turn` reads a
    box's markings bottom-up (PIN-MARK-PITCH).
    Layout measures and render draws this one build.
    """
    if not texts:
        return library.get(key)
    if key == GENERIC_BOX_KEY:
        return _box(texts, library, offsets or {}, sides or {}, turn=turn)
    msg = f"symbol {key!r} takes no texts; its drawn record carries {len(texts)} rows"
    raise SymdefError(msg)


def drawn_slots(key: str, texts: Sequence[Sequence[str]]) -> dict[str, str]:
    """The string of each slot of `drawn_symbol(key, texts)` that holds text, by slot id.

    A box marks each port (`marking.<name>`, the row's second cell, `derive.port_marking`).
    Empty texts, or a key that takes none, give no strings.
    """
    if not texts or key != GENERIC_BOX_KEY:
        return {}
    return {marking_slot(name): marking for name, marking in texts}
