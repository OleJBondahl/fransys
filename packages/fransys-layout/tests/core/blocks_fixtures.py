"""Hand-built problems and flows for the stage 2 tests: groups, cards, fans and hints.

A designation label is `Size(16, 8)` everywhere here. A column symbol is 16 wide; a reach
(left, right) makes the whole symbol that wide and hard, so no tag stagger lets like columns
"""

from __future__ import annotations

from dataclasses import replace
lazy from collections.abc import Iterable, Sequence

from options_fixtures import core_options
from turn_fixtures import views_of

from fransys_layout.core import Box, Facts, Hints, Net, PinRef, PlacementProblem, Size, Sym
from fransys_layout.core.flow_values import Attach, Block, BlockList, Cell, Column, End, Fan, FlowGraph, Lane
from fransys_model.kernel import natural_key

from .pack_fixtures import card as card_sym

AREA = Size(1312, 854)  # a page width of 1280 inside the 16 G margins
LABEL = {"": Size(16, 8)}


def sym(sid: str, group: str | None, reach: tuple[int, int] | None = None) -> Sym:
    """A column symbol: 16 wide on its wire, or with reach (left, right) that wide all hard."""
    body = Box(-reach[0], 0, sum(reach), 32) if reach else Box(-8, 0, 16, 32)
    return Sym(
        sid,
        group,
        LABEL,
        (),
        (),
        views=views_of(body, body, body, (), ("R0", "R180")),
        rank=0,
    )


def natural_ranks(ids: Iterable[str]) -> dict[str, int]:
    """Ranks in the natural order of hand-built ids, as a builder gives them."""
    return {x: i for i, x in enumerate(sorted(ids, key=natural_key))}


def ranked(syms: Sequence[Sym]) -> tuple[Sym, ...]:
    """The symbols with distinct ranks, as a builder gives them: by the rank a test set, then natural order."""
    by_id = natural_ranks(s.id for s in syms)
    ranks = {s.id: i for i, s in enumerate(sorted(syms, key=lambda s: (s.rank, by_id[s.id])))}
    return tuple(replace(s, rank=ranks[s.id]) for s in syms)


def box_sym(sid: str, group: str | None, pins: int, north: int = 0) -> Sym:
    """A box with pins p1.. in marking order (the first `north` face north, the rest south)."""
    return replace(card_sym(sid, pins, north=north), group=group, labels=LABEL)


def column(cid: str, *cells: str, pin: tuple[str, str] | None = None) -> Column:
    """One lane, head to foot; pin is a box pin at the head."""
    lane = Lane(tuple(Cell(s, "R0", None, None) for s in cells), 0)
    head = End("boxpin", pin=PinRef(*pin), lane=0) if pin else End("open")
    return Column(cid, (lane,), (head,), (End("open"),), 32 * len(cells), 16)


def fan(fid: str, *cols: str) -> Fan:
    """A fan whose legs are the given columns."""
    legs = tuple(Attach(c, 0, 0, PinRef("x", "p"), net="n") for c in cols)
    return Fan(fid, (f"net-{fid}",), (), legs, None, 1, "S")


def problem_of(syms: Sequence[Sym], hints: Hints | None = None, area: Size = AREA) -> PlacementProblem:
    return PlacementProblem(area, tuple(syms), (), hints=hints or Hints(), facts=Facts(far_ends=()))


def build(
    syms: Sequence[Sym],
    cols: Sequence[Column],
    fans: Sequence[Fan] = (),
    hints: Hints | None = None,
    area: Size = AREA,
) -> BlockList:
    """Stage 2 on a hand-built flow."""
    from fransys_layout.core.blocks import assign_blocks

    flow = FlowGraph(tuple(cols), tuple(fans), (), (), ())
    nets = tuple(Net(n, ()) for f in fans for n in f.nets)
    return assign_blocks(flow, replace(problem_of(ranked(syms), hints, area), nets=nets), core_options())


def flat(lists: BlockList) -> list[Block]:
    return list(lists.blocks)


def by_anchor(lists: BlockList) -> dict[str, Block]:
    """The blocks keyed by what they stand on: the anchor box, else the first column."""
    return {b.anchor or b.columns[0]: b for b in flat(lists)}


def ids(lists: BlockList) -> list[str]:
    """What each block stands on, in order: the anchor box, else its first column."""
    return [b.anchor or b.columns[0] for b in flat(lists)]


def loose(*groups: str, reach: tuple[int, int] | None = None) -> tuple[list[Sym], list[Column]]:
    """Column ci holds symbol si of the i-th group: one free column block per group."""
    syms = [sym(f"s{i}", g, reach=reach) for i, g in enumerate(groups, 1)]
    return syms, [column(f"c{i}", f"s{i}") for i in range(1, len(groups) + 1)]


def shaped_box(reaches: Sequence[tuple[int, int]], *, reverse: bool = False, north: int = 0) -> tuple[list[Sym], list[Column]]:
    """Box A1 (group PLC), column ci with symbol ki of reach (left, right) on pin pi.

    reverse puts column ci on pin p(n+1-i).
    """
    n = len(reaches)
    syms = [box_sym("A1", "PLC", n, north=north)]
    syms += [sym(f"k{i}", "CH", reach=r) for i, r in enumerate(reaches, 1)]
    cols = [column(f"c{i}", f"k{i}", pin=("A1", f"p{n + 1 - i if reverse else i}")) for i in range(1, n + 1)]
    return syms, cols


def box_case(n: int, width: int, *, reverse: bool = False, north: int = 0) -> tuple[list[Sym], list[Column]]:
    """Box A1 with n columns, each symbol's footprint width wide and centred on its wire."""
    return shaped_box([(width // 2, width // 2)] * n, reverse=reverse, north=north)
