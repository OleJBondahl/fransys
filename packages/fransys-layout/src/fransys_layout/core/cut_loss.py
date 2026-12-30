"""What a loss withdraws from the drawn conductors, and the plan the loop asks again from what stands (ACCOUNT-IN-PLAN, R3430)."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING

from .cut_bundle import bundled
from .cut_ledger import stand_class
from .cut_pieces import fan_pins
from .values import PinRef, Ref, RefEnd, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .flow_values import Column, Fan
    from .outputs import Refused

__all__ = ("arrowed", "restood", "stated", "whole", "withdrawn")

type Pair = tuple[PinRef, PinRef]
type Fans = tuple[Iterable[Fan], Iterable[Sequence[PinRef]]]


def _rides(u: PinRef, v: PinRef, fan_of: Mapping[PinRef, AbstractSet[PinRef]], ink: Collection[Pair]) -> bool:
    """The conductor from fan pin `u` to `v` rides `u`'s leg: `v` is on its fan, or no wire draws it (it rides an arrow or stub)."""
    return u in fan_of and (v in fan_of[u] or (u, v) not in ink)


def stated(lost: Iterable[Refused], columns: Iterable[Column], far_ends: Collection[Pair]) -> tuple[Refused, ...]:
    """Each loss by the conductors it drew: a box pin's wire meets one lane of a column, the pin may be wired to the cell of another.

    A box pin wired to no cell of the column lost no conductor there: the cut names the ones that leave the piece.
    """
    own = {(b.pin, c.sym): {x.sym for ln in col.lanes for x in ln.cells} for col in columns for b in col.box_pins for c in col.lanes[b.lane].cells}
    out: list[Refused] = []
    for r in lost:
        match r.ends:
            case (u, v) if (u, v) not in far_ends and (met := [(a, own[a, b.sym]) for a, b in ((u, v), (v, u)) if (a, b.sym) in own]):
                pin, cells = met[0]
                if wired := [far for near, far in far_ends if near == pin and far.sym in cells]:
                    out.append(replace(r, ends=(pin, *wired)))
            case _:
                out.append(r)
    return tuple(out)


def withdrawn(lost: Iterable[Refused], far_ends: Iterable[Pair], ink: Collection[Pair], fans: Fans) -> frozenset[Pair]:
    """The conductors the losses withdraw, both directions: a pair inside one loss, and the pairs a lost fan pin's leg carried.

    The router withholds a lost pin's leg (`route_trunk._withheld`), so the pairs that leg carried go; an ink pair to a pin off the fan
    has a wire of its own and stays. This is the one home of what a loss joins; the router decides only which pins it withheld.
    """
    pins = [frozenset(r.ends) for r in lost if r.ends]
    fan_of = fan_pins(*fans)
    return frozenset(
        (a, b) for a, b in far_ends for p in pins if (a in p and (b in p or _rides(a, b, fan_of, ink))) or (b in p and _rides(b, a, fan_of, ink))
    )


def _grown(r: Refused, held: Mapping[PinRef, Sequence[PinRef]]) -> Refused:
    """`r` with the far pins `held` names at each of its pins: a loss names every one it takes away, wired or riding (R7425)."""
    return replace(r, ends=tuple(dict.fromkeys((*r.ends, *(far for p in r.ends for far in held.get(p, ()))))))


def _spent(
    groups: Iterable[Refused],
    withheld: Mapping[PinRef, str],
    fans: tuple[Mapping[PinRef, AbstractSet[PinRef]], Collection[Pair]],
    conductors: tuple[Iterable[Pair], AbstractSet[Pair]],
) -> dict[PinRef, str]:
    """The fan pins a group names over no wire of their own whose fan conductors all go, with their nets (`whole`)."""
    fan_of, ink = fans
    far_ends, pairs = conductors
    return {
        x: g.net
        for g in groups
        for x in g.ends
        if x not in withheld
        and x in fan_of
        and all(_rides(x, p, fan_of, ink) for p in g.ends)
        and all((x, y) in pairs for a, y in far_ends if a == x and y in fan_of[x])
    }


def _joined(grown: Iterable[tuple[Refused, bool]]) -> tuple[Refused, ...]:
    """The groups with those of one net that share a pin made one, standing where the first stood: one reference joins a pin, not two."""
    out: list[Refused] = []
    for g, link in grown:
        near = [o for o in out if o.net == g.net and not set(o.ends).isdisjoint(g.ends) and (link or set(o.ends) != set(g.ends))]
        merged = replace(g, ends=tuple(dict.fromkeys(p for r in (*near, g) for p in r.ends)))
        out = [merged if o is near[0] else o for o in out if o is near[0] or o not in near] if near else [*out, g]
    return tuple(out)


def whole(
    lost: Iterable[Refused],
    far_ends: Iterable[Pair],
    ink: Collection[Pair],
    gone: tuple[AbstractSet[Pair], AbstractSet[str]],
    fans: Fans,
) -> tuple[tuple[Refused, ...], dict[PinRef, str]]:
    """Each loss that withdraws a conductor, with the placed far pin of every conductor `gone[0]` takes from one of its pins: both sides are marked.

    Also the pins the loop withholds, with their nets: the lost pins, and each fan pin a group names over no wire whose fan conductors all go.
    `gone[1]` are the symbols on a page. A lone pin that withdraws nothing gets no group (R3430 Q2).
    """
    pairs, placed = gone
    held: dict[PinRef, list[PinRef]] = {}
    for near, far in (pair for pair in far_ends if pair in pairs):
        held.setdefault(near, []).extend([far] * (far.sym in placed))
    lost = list(lost)
    named = [r for r in lost if len(r.ends) > 1 or any(p in held for p in r.ends)]
    withheld = {p: r.net for r in lost for p in r.ends}
    fan_of = fan_pins(*fans)
    spent: dict[PinRef, str] = {}
    while True:  # a spent pin keeps no arrow: its group names the pins its arrows carried too, which can spend more; the set only grows
        ridden = {x: [b for a, b in far_ends if a == x and b.sym in placed and (a, b) not in ink] for x in spent}
        groups = _joined((_grown(_grown(r, held), ridden), len(r.ends) > 1) for r in named)
        more = _spent(groups, withheld, (fan_of, ink), (far_ends, pairs))
        if more.keys() <= spent.keys():
            return groups, withheld | spent
        spent |= more


def _end(end: RefEnd, kept: Mapping[PinRef, int], down: AbstractSet[PinRef], gone: AbstractSet[Pair], named: AbstractSet[Pair]) -> list[RefEnd]:
    """`end` asked again where it stands, from the ink its pins keep: each withheld pin of a bundle end alone, the pins that stand together.

    A pin-stood end holds no column or row. A stub end drops each far pin a group already names, and goes when that leaves
    it no conductor to name (R2766 D).
    """
    pins = (end.pin, *end.also)
    if end.pin is None or not end.also or not any(p in down for p in pins):
        parts = [end]
    else:
        live, dead = [p for p in pins if p not in down], [p for p in pins if p in down]
        parts = (
            [replace(end, pin=live[0], also=tuple(live[1:]), far=tuple(f for f in end.far if not any((d, f) in gone for d in dead)))] if live else []
        )
        parts += [replace(end, pin=d, also=(), far=tuple(f for f in end.far if (d, f) in gone)) for d in dead]
    out = []
    for part in parts:
        stand = stand_class(kept[part.pin]) if part.pin is not None and part.pin in down and part.stand is not StandClass.PIN else None
        at = part if stand is None else replace(part, column=None, row=None, stand=stand) if stand is StandClass.PIN else replace(part, stand=stand)
        far = tuple(f for f in at.far if not any((p, f) in named for p in (at.pin, *at.also)))
        if far or not at.far:
            out.append(replace(at, far=far))
    return out


def arrowed(plan: Iterable[Ref], conductors: Collection[Pair], down: AbstractSet[PinRef]) -> list[Ref]:
    """`plan` with each arrow naming the conductors it still carries: none at a withheld pin, whose loss names them (R7425).

    An arrow that carries none goes (R3551).
    """
    out: list[Ref] = []
    for r in plan:
        if r.kind is not RefKind.ARROW or len(r.ends) == 1 or down.isdisjoint(p for e in r.ends for p in (e.pin, *e.also)):
            out.append(r)
            continue
        near, far = ([p for p in (e.pin, *e.also) if p and p not in down] for e in r.ends)
        if held := [(a, b) for a in near for b in far if (a, b) in conductors or (b, a) in conductors]:
            out.append(replace(r, ends=tuple(bundled(replace(e, pin=held[0][s]), dict.fromkeys(p[s] for p in held)) for s, e in enumerate(r.ends))))
    return out


def restood(
    plan: Iterable[Ref], down: AbstractSet[PinRef], groups: Iterable[Refused], gone: AbstractSet[Pair], ink: Collection[Pair]
) -> tuple[Ref, ...]:
    """`plan` with each stub end at a withheld pin asked again where it stands, from the ink less `gone` (CL2).

    A stub end drops each far pin a group in `groups` already names, so a conductor a loss carries is named once (R2766 D).
    """
    kept = Counter(near for near, far in ink if (near, far) not in gone)
    named = {(a, b) for r in groups for a in r.ends for b in r.ends if a != b}
    out: list[Ref] = []
    for r in plan:
        ends = tuple(x for e in r.ends for x in _end(e, kept, down, gone, named)) if r.kind is RefKind.STUB else r.ends
        if ends:
            out.append(replace(r, ends=ends))
    return tuple(out)
