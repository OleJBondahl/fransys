"""A row-read `wire=`: the maker of a wire with no row yet."""

from functools import partial
from typing import TYPE_CHECKING

from fransys_author.surface._rows import table

if TYPE_CHECKING:
    from fransys_author._power import SeriesPower
    from fransys_author.surface._ledger import Ledger
    from fransys_author.surface._wire import RowWire


def hint_maker(design: Ledger, wire: RowWire, *, power: SeriesPower) -> tuple[partial[None], partial[None]]:
    """The makers of a wire and of a parallel group with no row yet: the table in force and the size, no facet."""
    rows = {row.value: spec for row, spec in table(wire.rows, design._wiring).items()}
    hints = design._engine._wire_hints()
    said = {"rows": rows, "size": wire.size, "power": power}
    return partial(hints, **said), partial(hints._loop, **said)
