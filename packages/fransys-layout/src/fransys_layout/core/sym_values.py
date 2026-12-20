"""The symbol value of the placer core: Sym and the turned views the symdef layer measured.

Split from values.py (layout-0316); frozen plain data, lengths in G.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING
lazy from collections.abc import Mapping

from .errors import CoreError

if TYPE_CHECKING:
    from .values import Box, BoxSpec, Orientation, Pin, Side, Size


@dataclass(frozen=True, slots=True)
class PinTurn:
    """A pin at one orientation: its offset from the symbol origin and the side it faces."""

    dx: int
    dy: int
    side: Side


@dataclass(frozen=True, slots=True)
class Turned:
    """A symbol at one orientation, as the symdef layer measured it (SB4); the core only moves it.

    pins are in Sym.pins order. The core never derives one view from another.
    """

    body: Box
    keepout: Box
    footprint: Box
    pins: tuple[PinTurn, ...]
    row_footprint: Box | None = None
    ink: Box | None = None  # body and every slot but the designation's, what a label keeps off (TP4)
    texts: tuple[Box, ...] = ()  # the ink of each pin string (every slot but the designation's), what a marker keeps off


@dataclass(frozen=True, slots=True)
class Sym:
    """T1 to T3: row_group members at one column end in one row share y and use row_footprint.

    labels is the size of the designation symbol (the symdef layer's) per drawing set, keyed by its unit ("" the whole model); the text stage
    places it after the symbols and the footprint holds no text (R327). Text is the builder's. `rank` is the builder's place for the
    symbol among all (layout-0388): ties keep to its order, whatever the ids say.
    `wider` is `labels` again with a where-text page number of 2, 3, ... digits (R1883); empty for a symbol with no where-text.
    """

    id: str
    group: str | None
    unit: str
    labels: Mapping[str, Size]
    pins: tuple[Pin, ...]
    nodes: tuple[tuple[str, ...], ...]
    views: Mapping[Orientation, Turned]
    box: BoxSpec | None = None
    narrow: Sym | None = None
    """The layer's second, narrower drawing of this symbol: the core lays it when the first does not fit its row (R2250)."""
    row_group: str | None = None
    far_rung: bool = False
    """The builder's resolved `[layout.label]` value: the annex of this symbol has the far rung."""
    beside_upright: bool = False
    """The builder's resolved `[layout.label]` value: the annex of this symbol ends its ladder with the upright tag beside the body."""
    band: int | None = None
    item: str | None = None
    child_of: str | None = None
    rank: int = field(kw_only=True)
    wider: tuple[Mapping[str, Size], ...] = ()
    alone: Mapping[str, Size] = field(default_factory=dict)
    """`labels` again for the full-form tag a terminal prints when it stands alone in its run (STRIP-TAG-ONCE); empty for any other symbol."""

    @property
    def in_row(self) -> bool:
        """The one place that asks whether the symbol stands in a row group (an empty group counts as none)."""
        return bool(self.row_group)

    @property
    def r0(self) -> Turned:
        """The view at R0, which every symbol has (layout-0316: the flat reads come from it)."""
        view = self.views.get("R0")
        if view is None:
            msg = f"symbol {self.id} has no R0 view: its views are {list(self.views)}"
            raise CoreError(msg)
        return view

    @property
    def body(self) -> Box:
        """The body at R0."""
        return self.r0.body

    @property
    def keepout(self) -> Box:
        """The keep-out at R0."""
        return self.r0.keepout

    @property
    def footprint(self) -> Box:
        """The footprint at R0."""
        return self.r0.footprint

    @property
    def row_footprint(self) -> Box | None:
        """The strip-row footprint at R0, None for a symbol not in a strip."""
        return self.r0.row_footprint
