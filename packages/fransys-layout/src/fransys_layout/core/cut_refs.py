"""Stage 4, after the DP: the references the cut plans, and the findings it reports.

Arrows and tags per cut, a tag for each column spilled off a card, the P3 check (HEAD_OFF_LEGS) and a stub at each unit boundary pin
and each page-alone end.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .cut_costs import is_pair, ref_name
from .cut_ends import (
    Lanes,
    Maps,
    conductor_lanes,
    lane_ends,
    link_over_empty_rows,
    link_over_pinless,
    row_starts,
)
from .errors import CoreError
from .fan_head import fan_head, head_short
from .flow_values import tagged_pairs
from .order import pin_keys
from .topology_elements import is_free_sided
from .values import Finding, PinRef, Ref, RefEnd, RefKind

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from .cut_dp import Cut, Plan
    from .flow_values import BlockList, Column, FlowGraph
    from .values import Net, PlacementProblem


def copyable_fans(flow: FlowGraph, problem: PlacementProblem) -> frozenset[str]:
    """Fans whose hub is a free-sided symbol: it may be drawn again on each page the fan reaches.

    A hub whose n and s pins are both unit boundary pins is not: its copy joins nothing for a
    reader, so the cut plans an arrow pair (PAGE-CUT, R455).
    """
    syms = {s.id: s for s in problem.symbols}
    boundary = {p for u in problem.facts.units for p in u.boundary}
    return frozenset(
        f.id for f in flow.fans if f.hub is not None and is_free_sided(syms[f.hub]) and not {PinRef(f.hub, "n"), PinRef(f.hub, "s")} <= boundary
    )


def cut_sets(plan: Plan) -> tuple[set[int], set[int]]:
    """The page cuts, and the cuts that only start a row: the one test of which kind a cut is."""
    return (page := {k for _, k, _ in plan[:-1]}), {s - 1 for _, _, state in plan for s in row_starts(state)} - page


def references(
    cut: Cut,
    plan: Plan,
    maps: Maps,
    copyable: frozenset[str],
    wiring: tuple[Mapping[str, Lanes], Collection[tuple[PinRef, PinRef]]],
) -> list[Ref]:
    """One arrow pair per trunk per cut it crosses, one tag pair per page-cut two-pin net.

    A page cut through a trunk with a free-sided hub plans no arrow: the hub is copied instead.
    Each end carries its row and the pin of the reference nearest it on its page (cut_ends).
    """
    (page_of, row_of, _), (pins, conductors) = maps, wiring
    page_cuts, row_only = cut_sets(plan)
    out: list[Ref] = []
    for b in sorted(row_only | page_cuts):
        for kind, names in ((RefKind.ARROW, cut.bounds[b].fans), (RefKind.TAG, cut.bounds[b].nets)):
            for name in dict.fromkeys(names):
                if kind is RefKind.TAG and b not in page_cuts:
                    continue  # rows.toml:98 one page one wire: a row cut keeps its wire, no tag
                at = tuple((q, cut.seq[q].column) for q in (b, b + 1))
                lanes = tuple(tuple(x for x in ln if page_of[x[0]] == page_of[b]) for ln in pins[name]) if name in copyable else pins[name]
                if ends := lane_ends(conductor_lanes(lanes, b, maps, conductors) if kind is RefKind.TAG else lanes, at, maps):
                    out.append(Ref(name, kind, ends, 0))
    rows = {n: frozenset((page_of[i], row_of[i]) for p in lanes for i, _ in p) for n, lanes in pins.items()}
    return link_over_pinless(link_over_empty_rows(out, rows))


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


def _joined(refs: Sequence[Ref]) -> list[Ref]:
    """`refs` with the tag refs of one star merged into the first of them: its ends are theirs, one end for each pin and page."""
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
                ends.setdefault((e.pin or e.column, e.page), e)
        out[first] = replace(refs[first], ends=tuple(ends.values()))
        for i in rest:
            out[i] = None
    return [r for r in out if r is not None]


def with_copies(refs: Sequence[Ref], copied: Sequence[Ref]) -> list[Ref]:
    """`refs` less each tag pair a copy of its net ends at one of its pins, then the copies (PAGE-CUT).

    Tag refs of one net that share a pin are one star (`star_of`): they join into the first of them, so a pin holds
    one tag of its net and a pair inside a star adds nothing (MARKER-ONE-PER-PIN, R4695, R4711).
    """
    ended = {(r.net, e.pin) for r in copied for e in r.ends}
    kept = [r for r in refs if r.kind is not RefKind.TAG or not any((r.net, e.pin) in ended for e in r.ends)]
    return [*_joined(kept), *copied]


def on_pages(ref: Ref, where: Mapping[str, int]) -> Ref:
    """A reference planned before the DP, its ends put on the pages their columns came to."""
    return replace(ref, ends=tuple(replace(e, page=where[e.column or ""]) for e in ref.ends))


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
    """A column that left its box's card (CARD_OVERFULL) is tied to its box pin by one tag pair.

    The net is an attachment, not a fan, so the DP never sees it; the tag is paid whatever the cut.
    """
    columns = {c.id: c for c in flow.columns}
    nets = {n.id: n for n in problem.nets}
    out: list[Ref] = []
    keys = pin_keys(problem)
    for col in (c for b in blocks.blocks if b.kind == "column" for c in b.columns):
        for b in columns[col].box_pins:
            pin = _column_pin(columns[col], nets[b.net], keys)
            out.append(Ref(b.net, RefKind.TAG, (RefEnd(where[col], col, pin), RefEnd(where[b.pin.sym], None, b.pin)), 0))
    return out


def across(flow: FlowGraph, where: Mapping[str, int], nets: Iterable[Net] = ()) -> list[Ref]:
    """A tag pair for each across-body link (layout-0440), each handed link the cut left on one page (`Net.tagged`, layout-0508) and each apart pair.

    The cut plans the pair, so placement reserves its room; `with_copies` joins it with any ref of its net that shares a pin. An apart pair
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
    a cut tag pair whose pins the handed star already ends is dropped by `with_copies` (R4677).
    """
    keys = {(r.net, frozenset(e.pin for e in r.ends)) for r in tags}
    links = tuple(replace(ln, tagged=True) if (ln.net, frozenset(a.pin for a in ln.ends)) in keys else ln for ln in flow.cross_links)
    return flow if links == flow.cross_links else replace(flow, cross_links=links)


def head_off_legs(flow: FlowGraph, where: Mapping[str, int]) -> tuple[Finding, ...]:
    """P3, reported and not repaired: the head's page holds fewer legs than another page."""
    out: list[Finding] = []
    for fan in flow.fans:
        head = fan_head(fan)
        if head is None or (page := where.get(head.node)) is None:
            continue
        legs = [where[n] for a in fan.legs if (n := a.node) in where]
        if (short := head_short({page}, legs)) is not None:
            text = f"{fan.id}: the head's page holds {short[0]} of its legs, "
            text += f"another page holds {short[2]}"
            out.append(Finding("HEAD_OFF_LEGS", text, page, fan.id, other_page=short[1]))
    return tuple(out)


def row_tags(cut: Cut, plan: Plan, flow: FlowGraph) -> frozenset[str]:
    """The fans of a two-pin net that a cut tags, a row cut or a page cut: routing wraps their wire, they get no trunk (DANGLING-0223)."""
    page_cuts, row_only = cut_sets(plan)
    wrapped = {n for b in row_only | page_cuts for n in cut.bounds[b].nets}
    return frozenset(f.id for f in flow.fans if is_pair(f) and ref_name(f) in wrapped)
