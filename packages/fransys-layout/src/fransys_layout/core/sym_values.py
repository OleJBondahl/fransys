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
    bare: Turned | None = None  # this view without the N and S room granted to labels; None: none granted


@dataclass(frozen=True, slots=True)
class Sym:
    """T1 to T3: row_group members at one column end in one row share y and use row_footprint.

    labels is the size of the designation symbol (the symdef layer's) per drawing set, keyed by its unit ("" the whole model); the text stage
    places it after the symbols and the footprint holds no text (R327). Text is the builder's. `rank` is the builder's place for the
    symbol among all (layout-0388): ties keep to its order, whatever the ids say.
    """

    id: str
    group: str | None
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
    repeats: bool = False
    """The builder's word that the symbol may be drawn again, one on each page its conductors reach (`where_wired`)."""
    rank: int = field(kw_only=True)
    alone: Mapping[str, Size] = field(default_factory=dict)
    """`labels` again for the full-form tag a terminal prints when it stands alone in its run (STRIP-TAG-ONCE); empty for any other symbol."""
    lined: Mapping[str, Size] = field(default_factory=dict)
    """`labels` again with the shortest where-line under the tag: the size a repeat prints at least; empty unless `repeats`."""
    drop: Mapping[str, int] = field(default_factory=dict)
    """Per side "N" or "S", the least length of a trunk drop past a pin there: the name room (`Demand.drop`) or a frame's reach."""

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
