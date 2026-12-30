"""One symbol per page its conductors reach (WHERE-WIRED, R6796, R6844).

A symbol that `Sym.repeats` becomes one ordinary symbol per page a conductor to another symbol reaches. The pages are those of the
problem's own cut, made again from the original until a split comes again; the one with the fewest torn conductors is kept. A layout
that got a repeat has its measures read by one more cut of the original (R7106).
"""

from __future__ import annotations

import re
from dataclasses import fields, is_dataclass, replace
from typing import TYPE_CHECKING, NamedTuple, cast

from .anchors import reserved
from .blocks import assign_blocks
from .cut import cut_pages
from .cut_pieces import joined, key
from .order import order_blocks, sym_ranks
from .outline import framed
from .route_runs import lined_annexes
from .series_tree import leaves_of
from .topology import build_flow
from .topology_elements import netted_pins
from .values import PinRef
from .widen import HOST_KEYS

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from collections.abc import Set as AbstractSet

    from .cut_measured import Measured
    from .flow_values import BlockList, CutResult, FlowGraph
    from .values import Net, Options, PlacementProblem

__all__ = ("Opening", "named_back", "opening", "prepared", "where_wired")

# ids are the builder's words and hold no NUL, so a mark is never part of one
_MARK = re.compile("\x00[0-9]+")
type _Pair = tuple[PinRef, PinRef]
type _Drawn = Mapping[_Pair, PinRef]  # the near pin each conductor is drawn from
type _Became = Mapping[PinRef, tuple[PinRef, ...]]


class Opening(NamedTuple):
    """The stages of one problem to its first cut; `problem` is it reserved and framed."""

    problem: PlacementProblem
    flow: FlowGraph
    lists: BlockList
    cut: CutResult


def opening(problem: PlacementProblem, options: Options, measured: Measured | None, flow: FlowGraph | None = None) -> Opening:
    """What `where_wired` reads the pages off and the solve's first round starts from: one preparation for both (R7218)."""
    if flow is None:  # a later round passes its flow and keeps its problem as widened
        problem = prepared(problem, options)
        flow = build_flow(problem, options)
    arrows = measured.arrows if measured else None
    lists = order_blocks(assign_blocks(flow, problem, options, arrows), flow, options, problem, HOST_KEYS)
    return Opening(problem, flow, lists, cut_pages(lists, flow, problem, options, measured))


def prepared(problem: PlacementProblem, options: Options) -> PlacementProblem:
    """The problem the stages read: its anchors reserved and its outlines framed."""
    return framed(reserved(problem, options.wiring_grid), options)


def where_wired(problem: PlacementProblem, options: Options, measured: Measured | None = None) -> tuple[PlacementProblem, Opening | None]:
    """`problem` with each repeating symbol given once to every page its conductors reach, in the cut with `measured` when given; and its opening."""
    wired = _conductors(problem)
    if not wired:
        return problem, None
    drawn: _Drawn = dict[_Pair, PinRef]()
    seen, tried, opened = list[_Drawn](), list[tuple[int, int]](), list[Opening]()
    while drawn not in seen:
        seen.append(drawn)
        laid = _laid(problem, drawn)
        opened.append(opening(laid, options, measured))
        where = _pages(opened[-1])
        torn = sum(where[a.sym] != where[b.sym] for a, b in laid.facts.far_ends if named_back((a, b)) in wired)
        tried.append((torn, len(laid.symbols)))
        drawn = _drawn(problem, wired, where)
    best = tried.index(min(tried))
    return _laid(problem, seen[best]), opened[best]


def _conductors(problem: PlacementProblem) -> Mapping[_Pair, object]:
    """The conductors a page can cut at a repeating symbol, in the order given: two symbols, one net, not a power symbol at both ends."""
    repeats, net_of = {s.id for s in problem.symbols if s.repeats}, netted_pins(problem)
    anchored = {a.pin for a in problem.anchors}
    return dict.fromkeys(
        (a, b)
        for a, b in problem.facts.far_ends
        if a.sym != b.sym and repeats & {a.sym, b.sym} and a in net_of and net_of[a] == net_of.get(b) and not {a, b} <= anchored
    )


def _pages(opened: Opening) -> Mapping[str, int]:
    """The page of each symbol at the first cut."""
    return opened.cut.where


def _drawn(problem: PlacementProblem, wired: Iterable[_Pair], where: Mapping[str, int]) -> _Drawn:
    """The near pin each conductor of `wired` is drawn from, on a repeat where the symbol's own page is not its page; empty when none repeats."""
    repeats, pages = {s.id for s in problem.symbols if s.repeats}, {end.sym: {where[end.sym]} for pair in wired for end in pair}
    # a page both ends could repeat on is asked for last: another conductor may have given it by then
    for a, b in (pair for both in (False, True) for pair in wired if pair[0].sym in repeats and (pair[1].sym in repeats) == both):
        if not pages[a.sym] & pages[b.sym]:
            pages[a.sym].add(min(pages[b.sym]))
    drawn = dict[_Pair, PinRef]()
    for a, b in wired:
        if shared := pages[a.sym] & pages[b.sym]:
            page = min(((p != where[a.sym]) + (p != where[b.sym]), p) for p in shared)[1]
            drawn[a, b] = a if page == where[a.sym] else PinRef(f"{a.sym}\x00{page}", a.pin)
    return drawn if any(len(held) > 1 for held in pages.values()) else dict[_Pair, PinRef]()


def _parted(pins: tuple[PinRef, ...], became: _Became, stay: AbstractSet[PinRef], far: Iterable[_Pair]) -> list[tuple[PinRef, ...]]:
    """`pins` as the pins they became, one tuple per piece that a conductor of `far` or one symbol still joins; `stay` pins keep the original."""
    every = tuple(dict.fromkeys(at for p in pins for at in (*became.get(p, (p,)), *((p,) if p in stay else ()))))
    if every == pins:
        return [pins]
    piece = joined((*((a, b) for a, b in far if a in every and b in every), *((p, q) for p in every for q in every if p.sym == q.sym)))
    parts: dict[str, tuple[PinRef, ...]] = {}
    for p in every:
        parts[piece.find(key(p))] = (*parts.get(piece.find(key(p)), ()), p)
    return list(parts.values())


def _nets(problem: PlacementProblem, became: _Became, stay: AbstractSet[PinRef], far: tuple[_Pair, ...]) -> tuple[Net, ...]:
    out: list[Net] = []
    conducted = {p for pair in far for p in pair}
    for net in problem.nets:
        leaving = stay | {c.pin for c in net.cut}
        pieces = _parted(net.pins, became, leaving, far)
        live = [piece for piece in pieces if conducted & set(piece)] or pieces[:1]
        live[0] = (*live[0], *(p for piece in pieces if piece not in live for p in piece))
        out.extend(
            replace(
                net if i == 0 else replace(net, id=f"{net.id}\x00{i}", bundle=None),
                pins=piece,
                crosses_unit=net.crosses_unit and (len(live) == 1 or bool(leaving & set(piece))),
                cut=tuple(c for c in net.cut if c.pin in piece),
            )
            for i, piece in enumerate(live)
        )
    return tuple(out)


def _moved(problem: PlacementProblem, drawn: _Drawn, stay: AbstractSet[PinRef]) -> tuple[PlacementProblem, _Drawn]:
    """Each symbol that keeps no conductor on its own page moved to its first repeat's place, so it is not drawn twice."""
    far, ranks = problem.facts.far_ends, sym_ranks(problem)
    order = {s.id: (ranks[s.id], i, s.group) for i, s in enumerate(problem.symbols)}
    ends = {p for a, b in far if a.sym != b.sym for p in (drawn.get((a, b), a), drawn.get((b, a), b))}
    gone = {a.sym for a, _ in drawn} - {p.sym for p in ends | stay}
    first = {min(at.sym for at in drawn.values() if named_back(at.sym) == s): s for s in gone}
    beside = {s: min(order[b.sym] for (_, b), at in drawn.items() if at.sym == t) for t, s in first.items()}
    symbols = (replace(s, rank=beside[s.id][0], group=beside[s.id][2]) if s.id in beside else s for s in problem.symbols)
    return replace(problem, symbols=tuple(symbols)), {pair: PinRef(first.get(at.sym, at.sym), at.pin) for pair, at in drawn.items()}


def _laid(problem: PlacementProblem, drawn: _Drawn) -> PlacementProblem:
    """`problem` with the repeats `drawn` asks for, each in the group and at the rank of its first neighbour."""
    if not drawn:
        return problem
    facts, ids = problem.facts, {s.id for s in problem.symbols}
    stay = {a.pin for a in problem.anchors} | {a for a, b in facts.far_ends if b.sym not in ids} | {p for u in facts.units for p in u.boundary}
    problem, drawn = _moved(problem, drawn, stay)
    syms, ranks = {s.id: s for s in problem.symbols}, sym_ranks(problem)
    order = {s.id: (ranks[s.id], i, s.group) for i, s in enumerate(problem.symbols)}
    became, twins = dict[PinRef, tuple[PinRef, ...]](), dict[str, dict[str, tuple[int, int, str | None]]]()
    for (a, b), at in drawn.items():
        became[a] = tuple(dict.fromkeys((*became.get(a, ()), at)))
        if at != a:
            held = twins.setdefault(a.sym, {})
            held[at.sym] = min(held.get(at.sym, order[b.sym]), order[b.sym])
    far = tuple(dict.fromkeys((drawn.get((a, b), a), drawn.get((b, a), b)) for a, b in facts.far_ends if a.sym != b.sym or a.sym not in twins))
    became |= {  # a repeat is on a net by every pin its symbol is on it by: its pins are one node
        p: tuple(dict.fromkeys((*became.get(p, (p,)), *(PinRef(t.sym, p.pin) for t in at))))
        for net in problem.nets
        for p in net.pins
        if p.sym in twins and (at := [t for a in net.pins if a.sym == p.sym for t in became.get(a, ()) if t.sym != p.sym])
    }
    annexes = (
        *problem.annexes,
        *(replace(a, owner=t, alone=a.alone and replace(a.alone, owner=t)) for a in problem.annexes for t in twins.get(a.owner, ())),
    )
    return replace(
        problem,
        symbols=(
            *problem.symbols,
            *(replace(syms[s], id=t, rank=n[0], group=n[2], narrow=None) for s, held in twins.items() for t, n in held.items()),
        ),
        nets=_nets(problem, became, stay, far),
        anchors=(*problem.anchors, *(replace(a, pin=at) for a in problem.anchors for at in became.get(a.pin, ()) if at != a.pin)),
        facts=replace(
            facts,
            far_ends=far,
            groups=tuple(g for group in facts.groups for g in _parted(group, became, stay, far) if len(g) > 1),
            series=tuple(s for s in facts.series if not twins.keys() & set(leaves_of(s))),
        ),
        hints=replace(
            problem.hints,
            frames=tuple((unit, held.union(*(twins.get(s, ()) for s in held))) for unit, held in problem.hints.frames),
            apart=tuple(frozenset((sym, *held)) for sym, held in twins.items()),
        ),
        annexes=lined_annexes(annexes, {*twins, *(t for held in twins.values() for t in held)}),
        cores=tuple(replace(c, a=drawn.get((c.a, c.b), c.a), b=drawn.get((c.b, c.a), c.b)) for c in problem.cores),  # a name follows its core
    )


def named_back[T](value: T) -> T:
    """`value` with every repeat's mark taken off its ids, so a repeat reads as the symbol it repeats."""
    return cast("T", _unmarked(value))


def _unmarked(value: object) -> object:
    match value:
        case str():
            return _MARK.sub("", value) if "\x00" in value else value
        case tuple() | frozenset():
            return type(value)(map(_unmarked, value))
        case dict() | frozendict():
            return type(value)({_unmarked(k): _unmarked(v) for k, v in value.items()})
        case _ if is_dataclass(value) and not isinstance(value, type):
            return replace(value, **{f.name: _unmarked(getattr(value, f.name)) for f in fields(value) if f.init})
        case _:
            return value
