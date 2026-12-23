"""Stage 1, stands: where each box stands relative to the boxes it is wired to (BOX-BY-ITS-PINS).

One owner. The order (`order_bare`), the cut and x read the answers and decide nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import groupby, pairwise
from typing import TYPE_CHECKING

from .flow_values import Stand

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .sym_values import Sym
    from .values import Options, PinRef, PlacementProblem


@dataclass(frozen=True, slots=True)
class _Hung:
    """A box that would stand on its host: its wires and the host ranks of its first and last host pin."""

    stand: Stand
    first: int
    last: int
    width: int


def box_stands(problem: PlacementProblem, drawn: Mapping[str, Sym], options: Options, order: Sequence[str]) -> tuple[Stand, ...]:
    """One answer per box: `on-pins` on its host or `card`; hung boxes in host pin order."""
    hosts = dict(problem.facts.hangs)
    boxes = [i for i in order if drawn[i].box is not None]  # `order`: the symbol ids in natural order
    far = [(a, b) for a, b in problem.facts.far_ends if hosts.get(a.sym) == b.sym]
    found = {box: _hung(problem, drawn, (box, hosts[box]), far) for box in boxes if box in hosts}
    at = {(h.stand.host, h.stand.over, h.stand.wires[0][1]): h for h in found.values() if h is not None}
    hung = [at[k] for i in boxes for over in (True, False) for p in _pins(drawn[i]) if (k := (i, over, p)) in at]
    page = problem.area.w - 2 * options.margin.w
    on = [s for _, group in groupby(hung, lambda h: (h.stand.host, h.stand.over)) for s in _fitting(tuple(group), options, page)]
    standing = {s.box for s in on}
    rest = (Stand(b, "card") for b in boxes if b not in standing)
    return (*on, *rest)


def _pins(sym: Sym) -> tuple[str, ...]:
    """A box's pins in its marking order."""
    return sym.box.order if sym.box is not None else ()


def _fitting(group: Sequence[_Hung], options: Options, page: int) -> list[Stand]:
    """The boxes of one host edge, when they fit the page side by side and their host pins do not interleave."""
    width = sum(h.width for h in group) + options.column_gap_min * (len(group) - 1)
    apart = all(a.last < b.first for a, b in pairwise(group))
    return [h.stand for h in group] if width <= page and apart else []


def _hung(problem: PlacementProblem, drawn: Mapping[str, Sym], pair: tuple[str, str], far: Sequence[tuple[PinRef, PinRef]]) -> _Hung | None:
    """The box on its host's pins, or None: it needs no third party, opposite edges and pins in marking order."""
    box, host = pair
    sym, there = drawn[box], drawn[host]
    wires = {(a.pin, b.pin) for a, b in far if a.sym == box and b.sym == host}
    once = len({a for a, _ in wires}) == len(wires) == len({b for _, b in wires})
    if not wires or not once or sym.box is None or not _alone(problem, box, host):
        return None
    paired = _facing(sym, there, wires)
    if paired is None:
        return None
    dx = [p.dx for p in sym.pins]
    width = sym.box.lead + sym.box.tail + max(dx) - min(dx)
    over = {p.side for p in sym.pins} == {"S"}
    return _Hung(Stand(box, "on-pins", host, over, paired[0]), paired[1][0], paired[1][-1], width)


def _facing(sym: Sym, there: Sym, wires: AbstractSet[tuple[str, str]]) -> tuple[tuple[tuple[str, str], ...], list[int]] | None:
    """The wires in the box's marking order with their host pins' ranks, or None: opposite edges, ranks rising."""
    sides = {p.side for p in sym.pins}
    theirs = {b for _, b in wires}
    facing = {p.side for p in there.pins if p.id in theirs}
    if len(sides) != 1 or len(facing) != 1 or sides == facing or not sides | facing <= {"N", "S"} or sym.box is None or there.box is None:
        return None
    rank = {p: i for i, p in enumerate(there.box.order)}
    of = dict(wires)  # each box pin is wired once
    paired = tuple((p, of[p]) for p in sym.box.order if p in of)
    ranks = [rank[q] for _, q in paired]
    return (paired, ranks) if all(a < b for a, b in pairwise(ranks)) else None


def _alone(problem: PlacementProblem, box: str, host: str) -> bool:
    """True when no net of the box reaches a third symbol or leaves the set."""
    mine = [n for n in problem.nets if any(p.sym == box for p in n.pins)]
    return all(not n.cut and {p.sym for p in n.pins} <= {box, host} for n in mine)
