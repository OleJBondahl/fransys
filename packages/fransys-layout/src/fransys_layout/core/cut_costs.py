"""Stage 4, the unit's items and what a cut costs: trunks cut (arrows), two-pin nets (tags), P2."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from .blocks_hints import sheet_of

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from .cut_pack import Pack
    from .flow_values import Block, BlockList, Column, Fan, FlowGraph, Seat
    from .values import Options

    Sets = Sequence[tuple[str, frozenset[str]]]
    Sheets = Sequence[tuple[str, ...]]

TWO_ENDS = 2  # a trunk with two attachments is a two-pin net


@dataclass(frozen=True, slots=True)
class Item:
    """One cut unit: a column with its block; a whole block (card, bundle) never splits.

    at, lead and tail come from cut_pack's one left-pack of the unit: items i..j in one row are
    seq[j].at - seq[i].at + seq[i].lead + seq[j].tail wide, margin left out.
    """

    block: str
    column: str
    height: int  # item_height of the column
    whole: bool
    forced_break_before: bool
    at: int
    lead: int
    tail: int
    seat: Seat
    rise: int = 0
    row: int = 0  # the measured row the rise was read in
    together_key: str | None = None  # the together set that holds one of its symbols (`column_items`)
    sheet: tuple[str, ...] | None = None  # the sheet that names its block's group (`column_items`)
    host: str | None = None  # the host of a hung box's card, and of the host's own items (BOX-BY-ITS-PINS)
    tier: int = 0  # -1 a box hung over its host, 1 under it, 0 everything else

    @property
    def together(self) -> str | None:
        """The key the cut keeps in one row: the block of a whole block's item, else its together set."""
        return self.block if self.whole else self.together_key

    @property
    def bare(self) -> bool:
        """A seated column-less card: its column is its box, in no RowPlan.columns."""
        return self.seat != "none"


@dataclass(frozen=True, slots=True)
class Boundary:
    """A cut after one position: trunks it crosses (arrows), cut nets (tags), strict pairs (P2)."""

    arrows: int
    tags: int
    pairs: int
    fans: tuple[str, ...]
    nets: tuple[str, ...]


def with_wires(height: int, options: Options) -> int:
    """The one home of the wires margin a column's height holds beyond its cells."""
    return height + options.column_wire_lanes * options.wiring_grid


def item_height(column: Column, options: Options) -> int:
    """The one home of a column's row height: its cells and the wires round them."""
    return with_wires(column.height, options)


def column_items(
    unit: BlockList, flow: FlowGraph, options: Options, packed: Mapping[str, Pack], sets: tuple[Sets, Sheets] = ((), ())
) -> tuple[Item, ...]:
    """The unit's items over a given pack; `sets`: the symbol sets kept in a row, then the sheets, each kept on a page."""
    together, sheets = sets
    columns = {c.id: c for c in flow.columns}
    stands = _stand_tiers(flow)
    out: list[Item] = []
    for b in unit.blocks:
        if b.seat != "none" and not b.columns:
            host, tier = stands.get(b.anchor, (None, 0))
            out.append(replace(_bare_item(b, packed, _group({b.anchor}, together), sheet_of(b, sheets)), host=host, tier=tier))
        for i, col in enumerate(b.columns):
            height = item_height(columns[col], options)
            syms = {c.sym for lane in columns[col].lanes for c in lane.cells}
            out.append(
                Item(
                    b.id,
                    col,
                    height,
                    b.keep_whole,
                    b.forced_break_before and i == 0,
                    *packed[col],
                    seat="none",
                    together_key=_group(syms, together),
                    sheet=sheet_of(b, sheets),
                    host=stands.get(b.anchor, (None, 0))[0],
                )
            )
    return tuple(out)


def _stand_tiers(flow: FlowGraph) -> dict[str | None, tuple[str | None, int]]:
    """Per hung box and per host, its (host, tier)."""
    on = [s for s in flow.stands if s.kind == "on-pins"]
    return {s.host: (s.host, 0) for s in on} | {s.box: (s.host, -1 if s.over else 1) for s in on}


def _group(syms: Iterable[str | None], together: Sequence[tuple[str, frozenset[str]]]) -> str | None:
    return next((name for name, members in together if not members.isdisjoint(syms)), None)


def _bare_item(b: Block, packed: Mapping[str, Pack], together: str | None, sheet: tuple[str, ...] | None) -> Item:
    """A seated column-less card is one whole item named by its box (layout-0288)."""
    box = b.anchor or ""
    return Item(
        b.id,
        box,
        b.height_est,
        whole=True,
        forced_break_before=b.forced_break_before,
        **packed[box]._asdict(),
        seat=b.seat,
        together_key=together,
        sheet=sheet,
    )


def positions(seq: Sequence[Item], blocks: Mapping[str, Block]) -> dict[str, int]:
    """Position of each column, and of each box (its card block's first column)."""
    pos = {item.column: i for i, item in enumerate(seq)}
    for b in blocks.values():
        if b.anchor is not None and b.columns:
            pos[b.anchor] = pos[b.columns[0]]
    return pos


def is_pair(fan: Fan) -> bool:
    """A two-pin net: its cut is a tag, any other trunk's an arrow."""
    return len(fan.drivers) + len(fan.legs) == TWO_ENDS and len(fan.nets) == 1


def ref_name(fan: Fan) -> str:
    """The name a fan's references carry: its net for a two-pin net, else its own id."""
    return fan.nets[0] if is_pair(fan) else fan.id


class _Tally:
    """Per boundary: counts and names of what a cut there crosses."""

    def __init__(self, size: int) -> None:
        self.counts = {k: [0] * size for k in ("arrows", "tags", "pairs")}
        self.fans: list[list[str]] = [[] for _ in range(size)]
        self.nets: list[list[str]] = [[] for _ in range(size)]

    def add(self, span: tuple[int, int] | None, name: str, *, pair: bool) -> None:
        for b in range(*(span or (0, 0))):
            self.counts["tags" if pair else "arrows"][b] += 1
            self.counts["pairs"][b] += int(pair)
            (self.nets if pair else self.fans)[b].append(name)


def _span(names: Sequence[str], pos: Mapping[str, int]) -> tuple[int, int] | None:
    here = [pos[n] for n in names if n in pos]
    return (min(here), max(here)) if len(here) > 1 else None


def boundaries(
    seq: Sequence[Item],
    flow: FlowGraph,
    blocks: Mapping[str, Block],
) -> tuple[Boundary, ...]:
    """What a cut after each position crosses; a two-pin net is a tag, any other trunk an arrow."""
    pos = positions(seq, blocks)
    tally = _Tally(len(seq))
    for fan in flow.fans:
        name = ref_name(fan)
        tally.add(_span([a.node for a in fan.attached], pos), name, pair=is_pair(fan))
    for link in flow.cross_links:
        ends = [a.node for a in link.ends]
        tally.add(_span(ends, pos), link.net, pair=True)
    c = tally.counts
    return tuple(
        Boundary(
            c["arrows"][b],
            c["tags"][b],
            c["pairs"][b],
            tuple(tally.fans[b]),
            tuple(tally.nets[b]),
        )
        for b in range(len(seq) - 1)
    )


def cut_cost(b: Boundary, options: Options, *, page: bool) -> float:
    """Q cost of a cut; a page cut through a two-pin net is a P2 pair and costs a violation."""
    q = options.w_ref * (options.w_arrow * b.arrows + options.w_tag * b.tags)
    return q + (options.w_violation * b.pairs if page else 0.0)
