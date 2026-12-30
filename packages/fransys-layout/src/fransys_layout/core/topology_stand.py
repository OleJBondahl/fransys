"""Stage 1, stands: where each box stands relative to the boxes it is wired to (BOX-BY-ITS-PINS).

One owner. The order (`order_bare`), the cut and x read the answers and decide nothing.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import groupby, pairwise
from typing import TYPE_CHECKING

from .flow_values import Stand

if TYPE_CHECKING:
    from collections.abc import Container, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .sym_values import BoxSpec, Sym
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
    boxes = {i: spec for i in order if (spec := drawn[i].box) is not None}  # `order`: the symbol ids by rank
    far = [(a, b) for a, b in problem.facts.far_ends if hosts.get(a.sym) == b.sym]
    found = {box: _hung(problem, drawn, (box, hosts[box]), far) for box in boxes if box in hosts} | _touched(problem, drawn, boxes)
    at = {(h.stand.host, h.stand.over, h.stand.wires[0][1]): h for h in found.values() if h is not None}
    hung = [at[k] for i in boxes for over in (True, False) for p in _pins(drawn[i]) if (k := (i, over, p)) in at]
    page = problem.area.w - 2 * options.margin.w
    on = [s for _, group in groupby(hung, lambda h: (h.stand.host, h.stand.over)) for s in _fitting(tuple(group), options, page)]
    standing = {s.box for s in on}
    rest = (Stand(b, "card") for b in boxes if b not in standing)
    return (*on, *rest)


def chain_feet(stands: Sequence[Stand]) -> dict[str, tuple[str, int]]:
    """Per box and host of an on-pins stand: the host at the foot of its chain of hosts, and its tiers from there (-1 per box over)."""
    up = {s.box: (s.host, -1 if s.over else 1) for s in stands if s.kind == "on-pins" and s.host is not None}

    feet: dict[str, tuple[str, int]] = {}
    for of, (host, _) in up.items():
        for box in (of, host):
            root, tier = box, 0
            while root in up:
                root, step = up[root]
                tier += step
            feet[box] = (root, tier)
    return feet


def hung_on_pins(stands: Sequence[Stand], held: Container[str | None]) -> list[tuple[str, int, Stand]]:
    """Each on-pins stand with box and host in `held`, after the foot of its chain of hosts and its tiers from there.

    The one home of what hangs on a row: the cut counts it in a card's width, `place_x` solves it in the foot's row.
    """
    on = [s for s in stands if s.kind == "on-pins" and s.box in held and s.host in held]
    feet = chain_feet(on)
    return [(*feet[s.box], s) for s in on]


def _touched(problem: PlacementProblem, drawn: Mapping[str, Sym], boxes: Mapping[str, BoxSpec]) -> dict[str, _Hung]:
    """Each box that meets a box's mating edge with all its mated pins: it asks for no third party and no facing edge (MATE-TOUCHING)."""
    pairs: dict[tuple[str, str], dict[str, str]] = {}
    for inner, outer in problem.facts.touching:
        pairs.setdefault((inner.sym, outer.sym), {})[inner.pin] = outer.pin
    # a box wired past its host would stand those wires on the mating edge
    wired = {a.sym for a, b in problem.facts.far_ends if not {(a, b), (b, a)} & {*problem.facts.touching}}
    found: dict[str, _Hung] = {}
    for (box, host), of in pairs.items():
        if box not in boxes or host not in boxes or box in wired:
            continue
        theirs = {p.id: p for p in drawn[host].pins}
        faced = {theirs[m].side for q in of.values() if (m := theirs[q].mating)}
        if len(faced) != 1 or not faced <= {"N", "S"} or not all(theirs[q].mating for q in of.values()):
            continue
        rank = {p: i for i, p in enumerate(boxes[host].order)}
        wires = tuple((p, of[p]) for p in boxes[box].order if p in of)
        stand = Stand(box, "on-pins", host, faced == {"N"}, wires, touch=True)
        found[box] = _Hung(stand, rank[wires[0][1]], rank[wires[-1][1]], _width(boxes[box], drawn[box]))
    return found


def settled(problem: PlacementProblem, options: Options) -> PlacementProblem:
    """`problem` less the conductors its touching pairs make; a pair too wide for its page keeps them, as references (MATE-TOUCHING)."""
    if not problem.facts.touching:
        return problem
    drawn = {s.id: s for s in problem.symbols}
    held = {s.box for s in box_stands(problem, drawn, options, tuple(drawn)) if s.touch}
    pairs = tuple((a, b) for a, b in problem.facts.touching if a.sym in held)
    made = {*pairs, *((b, a) for a, b in pairs)}
    far = tuple(p for p in problem.facts.far_ends if p not in made)
    gone = {a for a, _ in pairs} - {a for a, _ in far}  # a pin with another conductor keeps its net
    facts = replace(
        problem.facts,
        far_ends=far,
        mates=tuple(m for m in problem.facts.mates if m not in made),
        groups=tuple(g for group in problem.facts.groups if len(g := tuple(p for p in group if p not in gone)) > 1),
        touching=pairs,
    )
    nets = tuple(replace(n, pins=tuple(p for p in n.pins if p not in gone)) for n in problem.nets)
    anchors = tuple(a for a in problem.anchors if a.pin not in gone)  # a touching pin draws no supply symbol of its own
    return replace(problem, facts=facts, nets=tuple(n for n in nets if n.pins), anchors=anchors)


def _width(spec: BoxSpec, sym: Sym) -> int:
    """A box's body width, from its pins and the body beyond them."""
    dx = [p.dx for p in sym.pins]
    return max(spec.past(p.id, p.dx - min(dx)) for p in sym.pins if p.id in spec.tail)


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
    over = _wired_sides(sym, wires) == {"S"}
    return _Hung(Stand(box, "on-pins", host, over, paired[0]), paired[1][0], paired[1][-1], _width(sym.box, sym))


def _wired_sides(sym: Sym, wires: AbstractSet[tuple[str, str]]) -> set[str]:
    """The edges the box's wired pins are on: a pin with a mating edge alone asks for none."""
    wired = {a for a, _ in wires}
    return {p.side for p in sym.pins if p.id in wired}


def _facing(sym: Sym, there: Sym, wires: AbstractSet[tuple[str, str]]) -> tuple[tuple[tuple[str, str], ...], list[int]] | None:
    """The wires in the box's marking order with their host pins' ranks, or None: opposite edges, ranks rising."""
    sides = _wired_sides(sym, wires)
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
