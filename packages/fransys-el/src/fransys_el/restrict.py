"""The restriction of the whole problem to one drawing scope (R520 B1).

`restriction` cuts the whole problem down to one scope. A net cut by a scope keeps its in-set pins and ends in a stub.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from fransys_layout.core import CutEnd, Facts, Hints, PlacementProblem, leaves_of

from .placement_annexes import label_annexes
from .placement_loose import touched_syms

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from fransys_layout.core import Net, Options, PinRef, Size

    from .scopes import DrawingScope

    type _Split = tuple[Collection[PinRef], Mapping[str, str], Collection[str]]


__all__ = ["Restriction", "restriction"]

_MIN_ENDS = 2  # a wire needs two ends


def _carriers(
    pins: tuple[PinRef, ...],
    boundary: Collection[PinRef],
    bare: Collection[PinRef],
    outward: Collection[PinRef] = (),
) -> tuple[PinRef, ...]:
    """The one in-set pin that carries a cut net's continuation, or none when no conductor leaves.

    A pin in `bare` has no conductor out, so no far end to name. Of the rest a unit boundary pin
    comes first (it stubs anyway), then a pin mated to one outside the set; else the first (R468).
    """
    able = [p for p in pins if p not in bare]
    if not able:
        return ()
    held = [p for p in able if p in boundary] or [p for p in able if p in outward] or able
    return (held[0],)


def _joined(net: Net, own: int, scopes: Sequence[DrawingScope]) -> bool | None:
    """For a net `scopes[own]` shares a terminal of with other sets: whether all its ends lie in them.

    A terminal drawn in two sets joins them for a reader (R652): the net needs no stub between them.
    Each set stubs the ends it holds whose far end lies outside the sets joined to it (R950).
    """
    pins = {p.sym for p in net.pins}
    group = {own}
    grown = True
    while grown:
        grown = False
        for i, other in enumerate(scopes):
            if i not in group and any(scopes[j].symbols & other.symbols & pins for j in group):
                group.add(i)
                grown = True
    if len(group) < _MIN_ENDS or len({p.sym for p in net.pins if p.sym in scopes[own].symbols}) < _MIN_ENDS:
        return None
    return pins <= set().union(*(scopes[i].symbols for i in group))


def _held(net: Net, pins: Sequence[PinRef], pieces: Mapping[PinRef, str]) -> dict[str, list[PinRef]]:
    """`pins` of `net` by the piece the set itself joins (`scopes.piece_names`)."""
    held: dict[str, list[PinRef]] = {}
    for pin in pins:
        held.setdefault(pieces.get(pin, net.id), []).append(pin)
    return held


def _apart(net: Net, pieces: Mapping[PinRef, str], inner: Collection[PinRef]) -> tuple[Net, ...]:
    """`net` as one `Net` per piece of two pins or more when it ends a unit's inner wire, which joins nothing here (R1542)."""
    held = _held(net, net.pins, pieces) if any(p in inner for p in net.pins) else {}
    parts = [(name, part) for name, part in held.items() if len(part) >= _MIN_ENDS]
    return (
        tuple(replace(net, id=name, pins=tuple(part), bundle=None if i else net.bundle) for i, (name, part) in enumerate(parts))
        if len(held) > 1
        else (net,)
    )


def _net(
    net: Net,
    symbols: Collection[str],
    carry: tuple[Collection[PinRef], Collection[PinRef], Collection[PinRef]],
    ends: Collection[tuple[PinRef, PinRef]],
    pieces: Mapping[PinRef, str],
) -> tuple[Net, ...]:
    """`net` with the pins inside `symbols`: one `Net` per piece the set itself joins that has a carrier, none when no pin is inside.

    A cut piece names in `cut` each pin that continues outside. `pieces`: each pin's piece (`scopes.piece_names`); the first keeps the bundle.
    `carry` is the `_carriers` boundary, bare and outward pins; `ends` the far ends, to find a conductor between in-set pins.
    """
    pins = tuple(p for p in net.pins if p.sym in symbols)
    if len(pins) == len(net.pins) or not pins:
        return (net,) if pins else ()
    held = _held(net, pins, pieces)
    found: list[Net] = []
    for name, part in held.items():
        cut = _carriers(tuple(part), *carry)
        # one symbol's pins joined by no conductor need no wire between them: only the stub is drawn
        alone = len({p.sym for p in part}) == 1 and not any(a in part and b in part for a, b in ends)
        if alone and cut:  # nothing joins its pins, so each with its own conductor out carries its own stub
            cut = tuple(p for p in part if p in cut or (p not in carry[1] and any(a == p and b not in part for a, b in ends)))
        if cut:
            one = replace(net, pins=cut if alone else tuple(part), cut=tuple(CutEnd(p) for p in cut))
            found.append(one if len(held) == 1 else replace(one, id=name, bundle=None if found else net.bundle))
    return tuple(found)


def _whole(
    net: Net, scope: DrawingScope, boundary: Collection[PinRef], ends: Collection[tuple[PinRef, PinRef]], pieces: Mapping[PinRef, str]
) -> tuple[Net, ...]:
    """`net` with the pins inside `scope` and no cut: one `Net` per piece the set itself joins (KI-1090), so no wire joins two pieces.

    A stub out of the unit stays at a boundary end that is the scope's own or printed in another document,
    and at an in-set pin whose conductor runs to a pin of the net that only the other joined set draws (R652).
    """
    held = _held(net, tuple(p for p in net.pins if p.sym in scope.symbols), pieces)
    found: list[Net] = []
    for name, pins in held.items():
        edge = any(p in boundary and (p.sym not in scope.away or p.sym in scope.abroad) for p in pins)
        edge = edge or any(a in pins and b in net.pins and b.sym not in scope.symbols for a, b in ends)
        one = replace(net, pins=tuple(pins), cut=(), crosses_unit=net.crosses_unit and edge)
        found.append(one if len(held) == 1 else replace(one, id=name, bundle=None if found else net.bundle))
    return tuple(found)


def _outward(mates: Iterable[tuple[PinRef, PinRef]], symbols: Collection[str]) -> frozenset[PinRef]:
    """The pins in `symbols` whose mate half stands outside: a cut by the mate."""
    found = set()
    for pair in mates:
        for here, there in (pair, (pair[1], pair[0])):
            if _inside(here, symbols) and not _inside(there, symbols):
                found.add(here)
    return frozenset(found)


def _inside(pin: PinRef, symbols: Collection[str]) -> bool:
    return pin.sym in symbols


def _carried(
    facts: Facts, scope: DrawingScope, other: Collection[str], split: tuple[Collection[PinRef], Mapping[PinRef, str]], unit: Mapping[str, str]
) -> Facts:
    """`facts` less the far ends `_apart` splits, and less the group ends in `other` (another unit) of a pin the container carries (model-0188).

    A far end goes only when both ends are inner-wire pins of one unit that this page does not join: in two pieces (R1542), or,
    with no piece to tell, the near pin not owned here (R1540). Every other far end stays (R7498).
    """
    inner, pieces = split
    owned = scope.symbols - scope.away | scope.abroad
    edge = {p for u in facts.units for p in u.boundary if p.sym in owned}
    theirs = {p for g in facts.groups for p in g if p.sym in scope.symbols and p not in edge}
    far = tuple(
        (a, b)
        for a, b in facts.far_ends
        if not (
            a in inner
            and b in inner
            and unit[a.sym] == unit[b.sym]
            and (pieces[a] != pieces[b] if a in pieces and b in pieces else a.sym not in owned)
        )
    )
    groups = tuple(tuple(p for p in g if not (p.sym in other and theirs.intersection(g))) for g in facts.groups)
    return replace(facts, far_ends=far, groups=groups)


def _carried_facts(
    problem: PlacementProblem, scope: DrawingScope, home: str, units: Mapping[str, str], split: tuple[Collection[PinRef], Mapping[PinRef, str]]
) -> tuple[Facts, set[PinRef]]:
    """The scope's `_carried` facts, and the pins left with no far end: their conductors stay off this page, so a cut has none to name."""
    other = {s.id for s in problem.symbols if units[s.id] != home} - scope.symbols
    carried = _carried(problem.facts, scope, other, split, units)
    return carried, {a for a, _ in problem.facts.far_ends} - {a for a, _ in carried.far_ends}


def _seen(
    problem: PlacementProblem, scope: DrawingScope, scopes: Sequence[DrawingScope], split: _Split, bare: Collection[PinRef]
) -> tuple[PlacementProblem, set[PinRef]]:
    """`problem` less the inner pairs whose far pin only its unit's printed document draws, and `bare` plus the pins left no way out (R6981)."""
    inner, unit, printed = split
    off = set(printed) - {s for one in scopes if one.of_unit == scope.of_unit for s in one.symbols}
    lost = {b for a, b in problem.facts.far_ends if a in inner and b in inner and unit[a.sym] == unit[b.sym] and b.sym in off}
    lost -= {p for g in (*problem.facts.mates, *(u.boundary for u in problem.facts.units)) for p in g}  # a mated or interface pin is not inside
    far = tuple((a, b) for a, b in problem.facts.far_ends if b not in lost)
    nets = tuple(replace(n, pins=tuple(p for p in n.pins if p not in lost)) for n in problem.nets)  # a net left whole here is not cut
    mute = {a for a, b in problem.facts.far_ends if b in lost} - {a for a, b in far if b.sym not in scope.symbols}
    return replace(problem, nets=nets, facts=replace(problem.facts, far_ends=far)), {*bare, *mute}


def _facts(facts: Facts, symbols: frozenset[str], bare: Collection[PinRef], gone: Collection[PinRef]) -> Facts:
    """The facts of one scope: each set cut to its symbols, each boundary and mate inside, each far end with its near pin inside.

    A mate with one half inside is `mated_out`. A boundary pin in `bare` has no conductor to name a stub's far end, so it is left out. A series
    region with a symbol outside is dropped: its neighbours share no net here.
    """
    units = tuple(replace(u, boundary=tuple(p for p in u.boundary if _inside(p, symbols) and p not in bare)) for u in facts.units)
    mates = tuple((a, b) for a, b in facts.mates if _inside(a, symbols) and _inside(b, symbols))
    mated_out = tuple((a, b) for a, b in facts.mates if _inside(a, symbols) != _inside(b, symbols))
    far = tuple((a, b) for a, b in facts.far_ends if _inside(a, symbols))
    series = tuple(s for s in facts.series if set(leaves_of(s)) <= symbols)
    kept = tuple(c for c in (frozenset(s & symbols) for s in facts.keep_whole) if len(c) >= _MIN_ENDS)
    shown = (tuple(p for p in group if p not in bare and p not in gone) for group in facts.groups)
    groups = tuple(g for g in shown if len(g) >= _MIN_ENDS and any(_inside(p, symbols) for p in g))
    hangs = tuple(h for h in facts.hangs if set(h) <= symbols)
    touching = tuple((a, b) for a, b in facts.touching if _inside(a, symbols) and _inside(b, symbols))
    return replace(
        facts,
        keep_whole=kept,
        units=units,
        mates=mates,
        series=series,
        far_ends=far,
        groups=groups,
        hangs=hangs,
        mated_out=mated_out,
        connectors=facts.connectors & symbols,
        touching=touching,
    )


def _hints(hints: Hints, names: Collection[str], scope: DrawingScope) -> Hints:
    """The orders whose every name stands in the scope, the scope's own page hints and its frames (R900 G9, R6858)."""
    return Hints(
        group_order=tuple(g for g in hints.group_order if g in names),
        order_pairs=tuple(p for p in hints.order_pairs if all(n in names for n in p)),
        item_pairs=tuple(
            (a, b) for x, y in hints.item_pairs if (a := tuple(n for n in x if n in names)) and (b := tuple(n for n in y if n in names))
        ),
        sheets=tuple(kept for sheet in hints.sheets if (kept := tuple(g for g in sheet if g in scope.sheets))),
        frames=scope.frames,
    )


@dataclass(frozen=True, slots=True)
class Restriction:
    """One scope's problem, with the ids of the nets it drops (R520 B1)."""

    problem: PlacementProblem
    dropped: frozenset[str]


def _scoped(
    problem: PlacementProblem,
    scope: DrawingScope,
    bare: Collection[PinRef],
    scopes: Sequence[DrawingScope],
    pieces: Mapping[PinRef, str],
) -> tuple[tuple[Net, ...], frozenset[str]]:
    """The scope's nets and the ids it drops."""
    boundary = {p for u in problem.facts.units for p in u.boundary}
    outward = _outward(problem.facts.mates, scope.symbols)
    own = scopes.index(scope) if scope in scopes else -1
    joined = {n.id for n in problem.nets if _joined(n, own, scopes)}
    ended = {*bare, *(a.pin for a in problem.anchors if a.pin not in outward)}  # an anchored pin ends its net, unless its mate stands outside
    far = problem.facts.far_ends
    cut = [(n, _net(n, scope.symbols, (boundary, ended, outward), far, pieces)) for n in problem.nets if n.id not in joined]
    nets = tuple(p for _, ps in cut for p in ps) + tuple(p for n in problem.nets if n.id in joined for p in _whole(n, scope, boundary, far, pieces))
    dropped = frozenset(o.id for o, ps in cut if not ps and any(p.sym in scope.symbols for p in o.pins))
    return nets, dropped


def restriction(  # noqa: PLR0913 -- the scope's problem takes the set's cut facts and its options [R1867]
    problem: PlacementProblem,
    scope: DrawingScope,
    bare: Collection[PinRef] = (),
    scopes: Sequence[DrawingScope] = (),
    *,
    options: Options,
    tags: Mapping[str, Mapping[str, Size]],
    units: Mapping[str, str],
    pieces: Mapping[PinRef, str] | None = None,
    inner: Collection[PinRef],
    printed: Collection[str] = (),
    boxes: Mapping[str, str] = frozendict(),
) -> Restriction:
    """The problem of one scope, in its unit (R6173), with its cut nets and `inner` (R1542) joining nothing; the whole problem when it holds all.

    `scopes` are every set: a net they share a terminal of is whole where its ends stand (R652). `units` (`scopes.sym_units`) is each symbol's own.
    `bare` pins never end a cut; `pieces` (`scopes.piece_names`) names each pin's piece: a cut net is one `Net` per piece.
    """
    problem, bare = _seen(problem, scope, scopes or (scope,), (inner, units, printed), bare)
    inside = tuple(s for s in problem.symbols if s.id in scope.symbols)
    carried, unnamed = _carried_facts(problem, scope, scope.home, units, (inner, pieces or {}))  # a copy is paged with its set: its unit
    if len(inside) == len(problem.symbols):
        return Restriction(
            replace(
                problem,
                symbols=inside,
                nets=tuple(m for n in problem.nets for m in _apart(n, pieces or {}, inner)),
                facts=carried,
                annexes=label_annexes(inside, options, scope.home, tags),
                hints=replace(problem.hints, frames=scope.frames),
                unit=scope.home,
            ),
            frozenset(),
        )
    nets, dropped = _scoped(problem, scope, {*bare, *unnamed}, scopes, pieces or {})
    nets = tuple(m for n in nets for m in _apart(n, pieces or {}, inner))
    anchors = tuple(a for a in problem.anchors if a.pin.sym in scope.symbols)
    touched = touched_syms(nets, anchors, problem.facts.mates, boxes)
    syms = tuple(s for s in inside if s.id in touched)
    names = {s.id for s in syms} | {s.group for s in syms if s.group}
    gone = {p for n in problem.nets if n.id in dropped for p in n.pins}  # a dropped net draws no conductor and no stub (drawn_nets `blocked`)
    facts = _facts(carried, frozenset(s.id for s in syms), bare, gone)
    part = PlacementProblem(
        problem.area,
        syms,
        nets,
        facts,
        _hints(problem.hints, names, scope),
        anchors,
        label_annexes(syms, options, scope.home, tags),
        scope.home,
        tuple(c for c in problem.cores if c.a.sym in names and c.b.sym in names),
    )
    return Restriction(part, dropped)
