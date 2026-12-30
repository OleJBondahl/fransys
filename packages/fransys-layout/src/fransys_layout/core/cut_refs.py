"""Stage 4, after the DP: the references the cut plans, and the findings it reports.

Arrows and tags per cut, a tag for each column spilled off a card, and a stub at each unit boundary pin and each page-alone end.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, cast

from .cut_costs import is_pair, positions
from .cut_ends import (
    Lanes,
    Maps,
    lane_ends,
    link_over_empty_rows,
    link_over_pinless,
    over_cut,
    row_starts,
)
from .cut_pieces import tied
from .errors import CoreError
from .flow_values import tagged_pairs
from .order import pin_keys
from .values import PinRef, Ref, RefEnd, RefKind

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from .cut_dp import Cut, Plan
    from .flow_values import BlockList, Column, Fan, FlowGraph
    from .sym_values import Sym
    from .values import Net, PlacementProblem


def cut_sets(plan: Plan) -> tuple[set[int], set[int]]:
    """The page cuts, and the cuts that only start a row: the one test of which kind a cut is."""
    return (page := {k for _, k, _ in plan[:-1]}), {s - 1 for _, _, state in plan for s in row_starts(state)} - page


def references(
    cut: Cut, plan: Plan, maps: Maps, pins: Mapping[str, Lanes], carried: Mapping[RefKind, Collection[tuple[PinRef, PinRef]]]
) -> list[Ref]:
    """One arrow pair per trunk per cut it crosses, one tag pair per conductor of a link or two-pin net a page cut severs.

    `carried`: the conductors the trunks hold, which arrows name, and the others, which tags name: each has one home (R7523).
    """
    page_of, row_of = maps
    page_cuts, row_only = cut_sets(plan)
    out: dict[Ref, None] = {}
    for b in sorted(row_only | page_cuts):
        for name in dict.fromkeys(cut.bounds[b].fans):
            at = tuple((q, cut.seq[q].column) for q in (b, b + 1))
            if ends := lane_ends(over_cut(pins[name], b, maps, carried[RefKind.ARROW]), pins[name], at, maps):
                out[Ref(name, RefKind.ARROW, ends, 0)] = None
        for name in dict.fromkeys(cut.bounds[b].nets if b in page_cuts else ()):  # rows.toml:98 one page one wire: a row cut keeps its wire, no tag
            for pair in over_cut(pins[name], b, maps, carried[RefKind.TAG]):
                out[Ref(name, RefKind.TAG, tuple(RefEnd(page_of[i], cut.seq[i].column, p, row_of[i]) for i, p in pair), 0)] = None
    rows = {n: frozenset((page_of[i], row_of[i]) for p in lanes for i, _ in p) for n, lanes in pins.items()}
    return link_over_pinless(link_over_empty_rows([*out], rows))


def tag_once(refs: Iterable[Ref], fans: Iterable[Fan]) -> list[Ref]:
    """One tag pair from a pin off the trunks to the pins one trunk joins in a row of another page: the others in `also` (R7551).

    Each further pair would lay its tag's lead on a tap of that trunk and draw the connection twice.
    """
    trunk = {a.pin: f.id for f in fans if not is_pair(f) for a in f.attached}
    groups: dict[object, list[Ref]] = {}
    for r in refs:
        off, on = [e for e in r.ends if e.pin not in trunk], [e for e in r.ends if e.pin in trunk]
        key = (r.net, off[0], on[0].page, on[0].row, trunk.get(on[0].pin)) if r.kind is RefKind.TAG and len(off) == len(on) == 1 else r
        groups.setdefault(key, []).append(r)
    return [_folded(first, rest, trunk) for first, *rest in groups.values()]


def _folded(first: Ref, rest: Sequence[Ref], trunk: Mapping[PinRef, str]) -> Ref:
    """`first`, its trunk end also standing for the trunk pins of `rest`."""
    more = tuple(e.pin for r in rest for e in r.ends if e.pin in trunk)
    return replace(first, ends=tuple(replace(e, also=(*e.also, *more)) if e.pin in trunk else e for e in first.ends))


_NetPin = tuple[str, PinRef]


def star_of(pairs: Iterable[Ref]) -> dict[_NetPin, frozenset[_NetPin]]:
    """The star of each (net, pin) the handed `pairs` end: the set of pins a chain of pairs links it to.

    Pairs join their end pins; two pins are in one star when a chain of pairs links them (MARKER-ONE-PER-PIN, R4695).
    """
    stars: dict[_NetPin, frozenset[_NetPin]] = {}
    for r in pairs:
        pins = [(r.net, e.pin) for e in r.ends if e.pin is not None]
        joined = frozenset(pins).union(*(stars.get(p, ()) for p in pins))
        stars.update(dict.fromkeys(joined, joined))
    return stars


def joined_tags(refs: Sequence[Ref]) -> list[Ref]:
    """`refs` with the tag refs of one star merged into the first of them: its ends are theirs, one end for each pin and page.

    Tag refs of one net that share a pin are one star (`star_of`), so a pin holds one tag of its net and a pair inside a star
    adds nothing (MARKER-ONE-PER-PIN, R4695, R4711).
    """
    stars = star_of(r for r in refs if r.kind is RefKind.TAG)
    groups: dict[object, list[int]] = {}
    for i, r in enumerate(refs):
        if r.kind is RefKind.TAG:
            groups.setdefault(next((stars[r.net, e.pin] for e in r.ends if e.pin is not None), i), []).append(i)
    out: list[Ref | None] = list(refs)
    for first, *rest in (g for g in groups.values() if len(g) > 1):
        ends: dict[tuple[PinRef | str | None, int], RefEnd] = {}
        for i in (first, *rest):
            for e in refs[i].ends:
                held = ends.get((e.pin or e.column, e.page), e)
                ends[e.pin or e.column, e.page] = replace(held, also=tuple(dict.fromkeys((*held.also, *e.also))))
        out[first] = replace(refs[first], ends=tuple(ends.values()))
        for i in rest:
            out[i] = None
    return [r for r in out if r is not None]


def on_pages(ref: Ref, where: Mapping[str, int]) -> Ref:
    """A reference planned before the DP, its ends put on the pages their columns came to."""
    if any(e.pin is None for e in ref.ends):
        msg = f"cut: net {ref.net}: a reference planned before the DP has an end with no pin"
        raise CoreError(msg)
    return replace(ref, ends=tuple(replace(e, page=where[e.column or cast("PinRef", e.pin).sym]) for e in ref.ends))


def _column_pin(column: Column, net: Net, keys: Mapping[PinRef, tuple[int, int]]) -> PinRef:
    """The first pin, by `keys`, that `net` has on a cell of `column`."""
    cells = {x.sym for ln in column.lanes for x in ln.cells}
    on = [p for p in net.pins if p.sym in cells]
    if not on:
        msg = (
            f"cut: net {net.id}: spilled column {column.id} holds none of its pins; "
            "a spilled tag is planned only for a column that holds a pin of the net"
        )
        raise CoreError(msg)
    return min(on, key=lambda p: keys[p])


def spilled(
    blocks: BlockList,
    flow: FlowGraph,
    where: Mapping[str, int],
    problem: PlacementProblem,
) -> list[Ref]:
    """A column that left its box's card (CARD_OVERFULL) and landed on another page is tied to its box pin by one tag pair.

    The net is an attachment, not a fan, so the DP never sees it; beside its card it is wired.
    """
    columns = {c.id: c for c in flow.columns}
    nets = {n.id: n for n in problem.nets}
    out: list[Ref] = []
    keys = pin_keys(problem)
    for col in (c for b in blocks.blocks if b.kind == "column" for c in b.columns):
        for b in (p for p in columns[col].box_pins if where[p.pin.sym] != where[col]):
            pin = _column_pin(columns[col], nets[b.net], keys)
            out.append(Ref(b.net, RefKind.TAG, (RefEnd(where[col], col, pin), RefEnd(where[b.pin.sym], None, b.pin)), 0))
    return out


def across(flow: FlowGraph, where: Mapping[str, int], nets: Iterable[Net] = ()) -> list[Ref]:
    """A tag pair for each across-body link (layout-0440), each handed link the cut left on one page (`Net.tagged`, layout-0508) and each apart pair.

    The cut plans the pair, so placement reserves its room; `joined_tags` joins it with any ref of its net that shares a pin. An apart pair
    (`Net.apart`, layout-0635) is a tag pair of its own and joins no link.
    """
    handed = tagged_pairs(nets)
    column = {a.pin: a.column for ln in flow.cross_links for a in ln.ends}
    cells = {c.sym: col.id for col in flow.columns for lane in col.lanes for c in lane.cells}
    wanted = [
        (ln.net, tuple(a.pin for a in ln.ends)) for ln in flow.cross_links if ln.tagged or (ln.net, frozenset(a.pin for a in ln.ends)) in handed
    ]
    for n in nets:  # a pin ends one tag of its net: apart pairs that share a pin are one pair
        pairs: list[tuple[PinRef, ...]] = []
        for ends in n.apart:
            hit = [o for o in pairs if set(o) & set(ends)]
            pairs = [o for o in pairs if o not in hit]
            pairs.append(tuple(dict.fromkeys(p for o in (*hit, ends) for p in o)))
        wanted += [(n.id, ends) for ends in pairs]
    return [
        Ref(net, RefKind.TAG, tuple(RefEnd(where[col or p.sym], col, p) for p in ends for col in [column[p] if p in column else cells.get(p.sym)]), 0)
        for net, ends in dict.fromkeys(wanted)
        if all(p.sym in where for p in ends)
    ]


def tag_links(flow: FlowGraph, tags: Collection[Ref]) -> FlowGraph:
    """`flow` with each link `across` planned as a tag pair flagged `tagged`: a planned pair is never routed, its markers join its ends.

    A handed link is one or the other: planned at every end by the cut and routed where its ends share a page, or a tag pair (R1727);
    a cut tag pair whose pins the handed star already ends is dropped by `joined_tags` (R4677).
    """
    keys = {(r.net, frozenset(e.pin for e in r.ends)) for r in tags}
    links = tuple(replace(ln, tagged=True) if (ln.net, frozenset(a.pin for a in ln.ends)) in keys else ln for ln in flow.cross_links)
    return flow if links == flow.cross_links else replace(flow, cross_links=links)


def row_tags(cut: Cut, plan: Plan, flow: FlowGraph, height: Iterable[Ref], symbols: Iterable[Sym]) -> frozenset[str]:
    """The fans of a two-pin net that a cut tags, a row, page or height cut: they get no trunk (DANGLING-0223).

    `height`: the height cut's references. A terminal's two connecting pins are one (`tied`, R7446).
    """
    page_cuts, row_only = cut_sets(plan)
    pos = positions(cut.seq, cut.by_id)
    node = {p: n[0] for n in tied(symbols) for p in n}
    tall = {frozenset(node.get(e.pin, e.pin) for e in r.ends) for r in height if r.kind is RefKind.TAG}
    spans = {f: [pos[a.node] for a in f.attached if a.node in pos] for f in flow.fans if is_pair(f)}  # not by name: a link may share it
    return frozenset(
        f.id
        for f, at in spans.items()
        if any(min(at) <= b < max(at) for b in row_only | page_cuts if at) or frozenset(node.get(a.pin, a.pin) for a in f.attached) in tall
    )
