"""Stage 4: one carrier per required conductor, decided at the cut, and per round from what each loss withdraws (CUT-LEDGER CL1).

A conductor is INK when both its pins stand on one page and no cut severs the pair (R1008); the router draws it.
Every other conductor is REF: the ink component of its near pin holds one reference end, or is covered by an arrow, tag
or anchor (a harness line covers nothing, R1157). A component apart from its group is joined by a loop pair or ended by a stub (A21).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from itertools import permutations
from typing import TYPE_CHECKING, NamedTuple, cast

from .cut_bundle import bundled
from .cut_drawn import carried_pins, column_joins, join_pairs, lane_pairs, mate_ends, mating_stands, pin_nets, stand_pins
from .cut_far import _mate_stubs, _named, _told, _told_pins
from .cut_pieces import fan_pins, hole_pin, join, joined, key, pairs, split, tied, trunked
from .flow_values import block_id
from .net_keys import is_lone_cut
from .order import pin_keys
from .topology_elements import netted_pins
from .values import PinRef, Ref, RefEnd, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Hashable, Iterable, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from fransys_model.kernel import UnionFind

    from .flow_values import Fan, FlowGraph
    from .outputs import Marker
    from .values import PagePlan, PlacementProblem

__all__ = ("Account", "account", "standing", "stub_bundles")

type Pair = tuple[PinRef, PinRef]
_PAIR = 2


@dataclass(frozen=True, slots=True)
class Account:
    """The cut's one account: the `(near, far)` pairs drawn as a wire on their page, and the stubs that carry the rest."""

    ink: frozenset[Pair]
    refs: tuple[Ref, ...]
    carried: frozenset[PinRef] = frozenset()  # JOINTS: the pins every conductor of which a stub at the pin carries
    leads: frozenset[PinRef] = frozenset()  # no field holds lead membership: the stub pins lack the held lead pins and hold crossing pins (R1577)
    unjoined: tuple[tuple[str, Pair], ...] = ()  # (net, (near, far)): pieces the loop must join, handed to the cut by `widen.tagged_by` (layout-0634)
    planned: tuple[Ref, ...] = ()  # the cut's references, each tag end naming its far pins out of the set (TAG-NAMES-FAR-END)


def _ink(far_ends: Collection[Pair], where: Mapping[str, int], severed: Collection[Pair]) -> frozenset[Pair]:
    """The drawn `(P, F)` pairs: its symbols share a page and the cut does not sever it (R1008): a cut-end pin keeps its neighbour."""
    return frozenset(
        (near, far)
        for near, far in far_ends
        if (near, far) not in severed and (page := where.get(near.sym)) is not None and page == where.get(far.sym)
    )


def _trunks(flow: FlowGraph, pages: Sequence[PagePlan]) -> set[tuple[str, int, int | None]]:
    """The (fan, page, row) places that hold a trunk: two or more of the fan's attachments stand there (`stand_class`)."""
    row_of = {k: (plan.page, r) for plan in pages for r, row in enumerate(plan.rows) for k in (*row.columns, *row.blocks)}
    held = Counter((f.id, *at) for f in flow.fans for a in f.attached if (at := row_of.get(a.column or block_id("box", a.pin.sym))))
    return {at for at, n in held.items() if n >= _PAIR}


def _mates_over_two_nets(problem: PlacementProblem) -> set[Pair]:
    """The mate pairs no one net holds: no wire can be laid for them, so each pin takes a reference (CL1)."""
    net_of = netted_pins(problem)
    return {(a, b) for a, b in mate_ends(problem) if net_of.get(a) is None or net_of.get(a) != net_of.get(b)}


def _severed(far_ends: Collection[Pair], planned: Sequence[Ref], trunks: Collection[tuple[str, int, int | None]]) -> set[Pair]:
    """The pairs the cut severs: those between a reference's own ends, and every pair at the lone end of an arrow (CUT-COPY-ENDS).

    An arrow with no other end here cuts the wire; an arrow between two of `trunks` on one page cuts none: they draw it. In a row with one
    pin of the fan there is no trunk: the arrow stands at the pin and carries the pair alone (R7425).
    """
    pins = [(r.kind, [e.pin for e in r.ends if e.pin]) for r in planned]
    lone = {p for kind, ends in pins if kind is RefKind.ARROW and len(set(ends)) == 1 for p in ends}
    arrows = [r for r in planned if r.kind is RefKind.ARROW and len({e.page for e in r.ends}) == 1]
    rows = {r for r in arrows if all((r.net, e.page, e.row) in trunks for e in r.ends)}
    apart = [[e.pin for e in r.ends if e.pin] for r in planned if r not in rows]
    return {pair for ends in apart for pair in permutations(ends, 2)} | {(a, b) for a, b in far_ends if a in lone or b in lone}


def _covered(problem: PlacementProblem, refs: Sequence[Ref], held: tuple[AbstractSet[PinRef], Sequence[AbstractSet[PinRef]]]) -> set[PinRef]:
    """The pins a reference stands at or for: an end or an anchor, a fan lane's pins, and the pins a join wire ties to one of them.

    A harness line covers none (R1157).
    """
    laned, joins = held
    covered = {e.pin for r in refs for e in r.ends if e.pin} | {a.pin for a in problem.anchors} | laned
    return covered.union(*(j for j in joins if not covered.isdisjoint(j)))


def stand_class(attachments: int, *, leg: bool = False) -> StandClass:
    """LEG: a one-sided pin on a fan; TRUNK_END: an attachment of a fan with two or more on its page; PIN: every other end (CL2)."""
    if leg:
        return StandClass.LEG
    return StandClass.TRUNK_END if attachments >= _PAIR else StandClass.PIN


def _page_pin(fan: Fan, page: int, where: Mapping[str, int], keys: Mapping[PinRef, tuple[int, int]]) -> PinRef | None:
    """The fan's first pin, by `keys`, that stands on `page`."""
    on = [a.pin for a in fan.attached if where.get(a.node) == page]
    return min(on, key=lambda p: keys[p]) if on else None


def _attached_on(fan: Fan, where: Mapping[str, int]) -> Counter[int]:
    """The fan's attachments on each page it stands on: the count `stand_class` takes (CL2)."""
    return Counter(where[n] for a in fan.attached if (n := a.node) in where)


def _fan_refs(problem: PlacementProblem, flow: FlowGraph, where: Mapping[str, int]) -> tuple[list[Ref], set[PinRef]]:
    """One stub per page of each fan whose net is a lone cut net (R499), listing the page's pins it ends, and the pins it lanes."""
    lone = {n.id for n in problem.nets if is_lone_cut(is_cut=bool(n.cut), pin_count=len(n.pins))}
    refs: list[Ref] = []
    laned: set[PinRef] = set()
    keys = pin_keys(problem)
    for fan in (f for f in flow.fans if lone & set(f.nets)):
        attached = fan.attached
        laned |= {a.pin for a in attached}
        pages = _attached_on(fan, where)
        refs += [
            Ref(
                fan.nets[0],
                RefKind.STUB,
                (
                    bundled(
                        RefEnd(p, None, _page_pin(fan, p, where, keys), stand=stand_class(pages[p])),
                        [a.pin for a in attached if where[a.node] == p],
                    ),
                ),
                0,
            )
            for p in pages
        ]
    return refs, laned


def stub_bundles(problem: PlacementProblem) -> tuple[frozenset[PinRef], ...]:
    """The pins a bundle's stub may stand for, before solve: each bundle with a lone cut net, its nets' pins (R5959).

    `_fan_refs` gives that bundle's fan one stub a page, listing a subset of these pins; el sizes `Options.stub_table` from them.
    """
    lone = dict.fromkeys(n.bundle.id for n in problem.nets if n.bundle and is_lone_cut(is_cut=bool(n.cut), pin_count=len(n.pins)))
    return tuple(frozenset(p for n in problem.nets if n.bundle and n.bundle.id == b for p in n.pins) for b in lone)


def _crossing(
    problem: PlacementProblem,
    flow: FlowGraph,
    where: Mapping[str, int],
    pins: tuple[AbstractSet[PinRef], AbstractSet[PinRef], AbstractSet[PinRef]],
) -> list[Ref]:
    """One stub per crossing net at its boundary pins, its page-alone ends where none is placed and every pin wired out of the set, not in `held`.

    `pins` is `held`, `carried`, `undrawn`: only an undrawn pin stands; one wired to a far pin in no page of this set is undrawn (layout-0338, S4).
    """
    held, carried, undrawn = pins
    wired_out = {a for a, b in problem.facts.far_ends if b.sym not in where}
    boundary = {p for u in problem.facts.units for p in u.boundary}
    on = {a.pin: _attached_on(f, where) for f in flow.fans for a in f.attached}
    mated = mating_stands(problem)
    out: list[Ref] = []
    for net in (n for n in problem.nets if n.crosses_unit):
        placed = [p for p in net.pins if p.sym in where]
        pages = [where[p.sym] for p in placed]
        edged = any(p in boundary for p in placed)
        ends = tuple(
            RefEnd(where[p.sym], None, p, stand=StandClass.PIN if p in mated else stand_class(on[p][where[p.sym]] if p in on else 0))
            for p in placed
            if p in undrawn
            and ((p in wired_out and p not in carried) or (p not in held and (p in boundary or (pages.count(where[p.sym]) == 1 and not edged))))
        )
        if ends:
            out.append(Ref(net.id, RefKind.STUB, ends, 0))
    return out


def _leads(problem: PlacementProblem, flow: FlowGraph, where: Mapping[str, int]) -> dict[PinRef, None]:
    """The cut pins no wire on their own page joins: no other pin of their net stands there (R481), in net order.

    A fan lane or an open end has its own wire. `where` maps a symbol to its page; a symbol it does not name is on no page.
    """
    wired = {a.pin for f in flow.fans for a in f.attached} | {e.pin for c in flow.columns for e in (*c.heads, *c.feet) if e.kind == "open"}
    out: dict[PinRef, None] = {}
    for net in problem.nets:
        for pin in (p for p in net.pins if p.sym in where and p not in wired):
            pages = {where.get(q.sym) for q in net.pins if q != pin}
            if where[pin.sym] not in pages and (net.cut or pages):
                out[pin] = None
    return out


def _lead_stubs(leads: Collection[PinRef], where: Mapping[str, int], net_of: Mapping[PinRef, str], held: AbstractSet[PinRef]) -> list[Ref]:
    """One stub at each lead pin not in `held`."""
    return [Ref(net_of[p], RefKind.STUB, (RefEnd(where[p.sym], None, p),), 0) for p in leads if p not in held]


class _Held(NamedTuple):
    """What the cut holds while it mends a group: the problem, each symbol's page and piece, each pin's net, a fan lane's pins, the join wires."""

    problem: PlacementProblem
    where: Mapping[str, int]
    piece: Mapping[str, Hashable]
    net_of: Mapping[PinRef, str]
    laned: AbstractSet[PinRef]
    joins: Sequence[AbstractSet[PinRef]]
    conductors: AbstractSet[Pair]
    drawn: AbstractSet[PinRef]  # every conductor of these is a wire: a stub at one would name its own wire

    def stubs(self, pin: PinRef) -> list[Ref]:
        return [] if pin in self.drawn else [Ref(self.net_of[pin], RefKind.STUB, (RefEnd(self.where[pin.sym], None, pin),), 0)]

    def covered(self, refs: Sequence[Ref]) -> set[PinRef]:
        return _covered(self.problem, refs, (self.laned, self.joins))


def _apart(parts: Sequence[list[PinRef]], ended: AbstractSet[PinRef], touched: AbstractSet[PinRef]) -> tuple[list[PinRef], list[PinRef]] | None:
    """The first piece no stub ends, a piece a reference touches before one none does (so the pin order of a group decides nothing), and the rest."""
    left = [p for p in parts if ended.isdisjoint(p)]
    first = next((p for p in left if not touched.isdisjoint(p)), next(iter(left), None))
    return None if first is None else (first, [q for p in parts if p is not first for q in p])


def _at(held: _Held, pin: PinRef) -> tuple[int, int]:
    """The (page, row) of the piece `pin` stands in: its place along a lane."""
    page, row = cast("tuple[int, int | None]", held.piece[pin.sym])
    return page, row or 0


def _chained(joined: tuple[str, Pair], held: _Held, wired: UnionFind[str]) -> list[tuple[str, Pair]]:
    """The pairs joining the two pieces of `joined`: one per conductor from the last place on the lane (page, row) before its far pin (R6557).

    A pair names a conductor: a nearer piece that has none to the far piece takes no pair. `joined` stands only where no conductor joins the two.
    """
    net, (near, far) = joined
    mine, its = (
        [p for p, n in held.net_of.items() if n == held.net_of[near] and p.sym in held.piece and wired.find(key(p)) == wired.find(key(end))]
        for end in (near, far)
    )
    direct = [(net, (p, q)) for p in mine for q in its if (p, q) in held.conductors or (q, p) in held.conductors]
    before = [at for _, (p, _) in direct if (at := _at(held, p)) < _at(held, far)]
    return [d for d in direct if _at(held, d[1][0]) == max(before)] if before else direct or [joined]


def _mend(group: Sequence[PinRef], held: _Held, refs: tuple[Sequence[Ref], list[Ref]], wired: UnionFind[str]) -> list[tuple[str, Pair]]:
    """The stubs and join pairs of one required group: a piece no reference touches is ended by a stub, a piece one touches is joined by a pair.

    A join stands in the routing loop as a fallback tag pair, never as a reserved stub: a stub moved the cut pass over pass (R1711).
    """
    planned, made = refs
    far_ends = held.problem.facts.far_ends
    ended = held.covered([r for r in (*planned, *made) if r.kind is RefKind.STUB or len(r.ends) < _PAIR]) | _told_pins(planned)
    touched = held.covered([*planned, *made])
    unjoined: list[tuple[str, Pair]] = []
    while apart := _apart(split(group, held.piece, wired, held.conductors), ended, touched):
        part, rest = apart
        if touched.isdisjoint(part) or not rest:
            pin = hole_pin(part, far_ends, held.net_of)
            made += held.stubs(pin)
            ended.add(pin)
        else:
            unjoined += _chained(join(part, rest, far_ends, held.net_of), held, wired)
            wired.union(key(unjoined[-1][1][0]), key(unjoined[-1][1][1]))
    return unjoined


def _made(
    problem: PlacementProblem,
    where: Mapping[str, int],
    ink: Collection[Pair],
    held: tuple[Sequence[Ref], set[PinRef], Mapping[str, Hashable]],
    leads: tuple[Collection[PinRef], FlowGraph],
) -> tuple[list[Ref], list[tuple[str, Pair]]]:
    """The stubs the cut adds and the pairs the loop joins (layout-0508 A21).

    `held` is the references planned, the pins a fan lane covers and each symbol's piece (its row); `_mend` stubs or joins its pieces.
    """
    planned, laned, piece = held
    joins = column_joins(leads[1].columns)
    far_ends = problem.facts.far_ends
    net_of = pin_nets(problem)
    covered = _covered(problem, planned, (laned, joins))
    drawn = _drawn(far_ends, ink)
    standing = {*ink, *_on_lane(problem, leads[1], where, (ink, planned))}
    undrawn = {a for a, b in far_ends if (a, b) not in standing}
    carried = _covered(problem, (), (laned, joins)) | drawn | _told_pins(planned)
    made = _crossing(problem, leads[1], where, (covered | drawn, carried, undrawn))
    made += _lead_stubs(leads[0], where, net_of, covered | {e.pin for r in made for e in r.ends if e.pin})
    wired = joined([*ink, *pairs(planned, net_of), *trunked(leads[1], where, net_of), *join_pairs(leads[1].columns)])
    seen = _Held(problem, where, piece, net_of, laned, joins, set(far_ends), drawn)
    return made, [pair for group in problem.facts.groups for pair in _mend(group, seen, (planned, made), wired)]


def account(problem: PlacementProblem, flow: FlowGraph, where: Mapping[str, int], planned: Sequence[Ref], pages: Sequence[PagePlan]) -> Account:
    """The ink of the cut, a stub at each lead pin no reference stands at, and one at a pin of each drawn piece no reference carries.

    `planned`: the arrows and tags the cut made. A piece's stub stands at its first pin wired to a pin outside it.
    """
    far_ends = problem.facts.far_ends
    planned = _told(planned, problem, where)
    ink = _ink(far_ends, where, _severed(far_ends, planned, _trunks(flow, pages)) | _mates_over_two_nets(problem))
    fanned, laned = _fan_refs(problem, flow, where)
    cells = {c.id: [cell.sym for lane in c.lanes for cell in lane.cells] for c in flow.columns}
    piece = {s: (plan.page, r) for plan in pages for r, row in enumerate(plan.rows) for col in row.columns for s in (col, *cells.get(col, ()))}
    lead = _leads(problem, flow, where)
    made, unjoined = _made(problem, where, ink, (planned, laned, {s: piece.get(s, (p, None)) for s, p in where.items()}), (lead, flow))
    carried = {p for _, (a, b) in unjoined for p in ((a, b), (b, a))}  # a join the loop stands carries its conductor: no leg beside it (KI-710)
    tagged = pairs([r for r in planned if r.kind is RefKind.TAG], pin_nets(problem))  # a tag pair carries its own conductor, no other at its pin
    kept, legs = _legs(problem, flow, where, pages, (ink | carried | tagged, made, planned))
    stubs = [*_merged([*kept, *fanned]), *legs]
    refs = _named([*stubs, *_mate_stubs(problem, where, ink, stubs)], problem, ink | tagged)
    mating = mating_stands(problem)
    return Account(ink, tuple(refs), carried_pins([*planned, *refs], ink, mating), frozenset(lead.keys() - mating), tuple(unjoined), tuple(planned))


def _drawn(far_ends: Collection[Pair], ink: Collection[Pair]) -> set[PinRef]:
    """The pins whose every conductor is drawn: they carry no marker, and a stub at one would name no conductor that leaves."""
    return {a for a, _ in far_ends} - {a for a, b in far_ends if (a, b) not in ink}


def _fan_ends(
    fan: Fan, at: tuple[Mapping[str, int], Mapping[tuple[int, str], int]], held: tuple[AbstractSet[PinRef], AbstractSet[PinRef]]
) -> dict[int, list[RefEnd]]:
    """The leg ends of the fan's `legged` pins by page. A pin whose leg found no line (`legless`) stands as a trunk end."""
    where, rows = at
    legged, legless = held
    by_page: dict[int, list[RefEnd]] = {}
    for a in fan.attached:
        if a.pin not in legged or a.column is None or a.column not in where or (where[a.column], a.column) not in rows:
            continue
        page, row = where[a.column], rows[where[a.column], a.column]
        end = RefEnd(page, a.column, a.pin, row, StandClass.TRUNK_END if a.pin in legless else stand_class(0, leg=True))
        by_page.setdefault(page, []).append(end)
    return by_page


def _on_lane(problem: PlacementProblem, flow: FlowGraph, where: Mapping[str, int], wired: tuple[Collection[Pair], Sequence[Ref]]) -> set[Pair]:
    """The conductors whose far pin is on the pin's own fan and in its drawn piece (ink, trunks, arrow pairs): drawn as a lane (C2, R3564)."""
    ink, arrows = wired
    net_of = pin_nets(problem)
    fan_of = fan_pins(flow.fans, tied(problem.symbols))
    piece = joined([*ink, *pairs(arrows, net_of), *trunked(flow, where, net_of)])
    return {(a, b) for a, b in problem.facts.far_ends if b in fan_of.get(a, ()) and piece.find(key(a)) == piece.find(key(b))}


def _legs(
    problem: PlacementProblem,
    flow: FlowGraph,
    where: Mapping[str, int],
    pages: Sequence[PagePlan],
    wired: tuple[Collection[Pair], Sequence[Ref], Sequence[Ref]],
) -> tuple[list[Ref], list[Ref]]:
    """`wired` is the ink and the stubs `made`, split into the stubs that stand as they are and the LEG stubs of one-sided fan pins (ONE-SIDED-PIN).

    A leg stands at the trunk end of its pin's lane, with that row, one a pin. A conductor to a far pin on the pin's own fan and in its
    drawn piece (a lane the arrow plan continues) is drawn, so it takes no leg (CUT-CONTINUATION C2).
    """
    ink, made, arrows = wired
    net_of = pin_nets(problem)
    stubbed = {e.pin for r in made for e in r.ends if e.pin}
    stands = stand_pins(problem.facts.far_ends, (ink, flow.fans, stubbed), problem.symbols, lanes=lane_pairs(flow.columns, net_of))
    sided = {p for p, at in stands.items() if not any(at.values())}
    rows = {(plan.page, c): r for plan in pages for r, row in enumerate(plan.rows) for c in row.columns}
    drawn = {*ink, *_on_lane(problem, flow, where, (ink, arrows))}
    undrawn = {a for a, b in problem.facts.far_ends if (a, b) not in drawn}
    legged = (sided & undrawn) - mating_stands(problem).keys()  # MARKER-FREE-SIDE (R1308, R1541), and no leg at a mated pin
    held = (legged, {p for n in problem.nets for p in n.legless})  # legless: no leg line, a trunk end
    legs: list[Ref] = []
    carried: set[PinRef | None] = set()
    for fan in flow.fans:
        for ends in _fan_ends(fan, (where, rows), held).values():
            legs += [Ref(net_of[pin], RefKind.STUB, (e,), 0) for e in ends if (pin := e.pin) is not None and pin in net_of]
            carried |= {e.pin for e in ends}
    return [replace(r, ends=k) for r in made if (k := tuple(e for e in r.ends if e.pin not in carried))], legs


def _merged(kept: Sequence[Ref]) -> list[Ref]:
    """One stub a net: the PIN ends of a net's stubs stand in one reference (R804)."""
    by: dict[str, list[Ref]] = {}
    for r in kept:
        by.setdefault(r.net, []).append(r)
    return [
        Ref(n, RefKind.STUB, tuple(e for r in rs for e in r.ends), 0)
        if len(rs) > 1 and all(e.stand is StandClass.PIN for r in rs for e in r.ends)
        else rs[0]
        for n, rs in by.items()
    ]


def standing(problem: PlacementProblem, flow: FlowGraph, where: Mapping[str, int], markers: Iterable[Marker]) -> set[PinRef]:
    """The pins a placed marker, an anchor, a fan lane or a join stands at or for: `_covered` over the markers the core placed."""
    ends = tuple(RefEnd(m.page, None, p) for m in markers for p in (m.end, *m.also))
    return _covered(problem, [Ref("", RefKind.STUB, ends, 0)], (_fan_refs(problem, flow, where)[1], column_joins(flow.columns)))
