"""What a loss withdraws from the drawn conductors, and the plan the loop asks again from what stands (ACCOUNT-IN-PLAN, R3430)."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING

from .cut_ledger import stand_class
from .cut_pieces import fan_pins
from .flow_values import block_id
from .values import PinRef, Ref, RefEnd, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .flow_values import Attach, Fan
    from .outputs import Refused
    from .values import PagePlan

__all__ = ("arrowed", "restood", "whole", "withdrawn")

type Pair = tuple[PinRef, PinRef]
type Fans = tuple[Iterable[Fan], Iterable[Sequence[PinRef]]]


def _rides(u: PinRef, v: PinRef, fan_of: Mapping[PinRef, AbstractSet[PinRef]], ink: Collection[Pair]) -> bool:
    """The conductor from fan pin `u` to `v` rides `u`'s leg: `v` is on its fan, or no wire draws it (it rides an arrow, copy or stub)."""
    return u in fan_of and (v in fan_of[u] or (u, v) not in ink)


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


def _reach(pairs: Iterable[Pair], ink: Collection[Pair], down: AbstractSet[PinRef]) -> list[PinRef]:
    """The far pins a loss names at one pin: its withdrawn ink partners, and its arrow riders when no partner stays live (Q6 b)."""
    partners = [far for near, far in pairs if (near, far) in ink]
    riders = [far for near, far in pairs if (near, far) not in ink]
    return partners + (riders if all(far in down for far in partners) else [])


def _grown(r: Refused, held: Mapping[PinRef, list[Pair]], ink: Collection[Pair], down: AbstractSet[PinRef]) -> Refused:
    """`r` with the far pins `held` names at each of its pins."""
    pins = r.ends
    return replace(r, ends=tuple(dict.fromkeys((*pins, *(far for p in pins for far in _reach(held.get(p, ()), ink, down))))))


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
    held: dict[PinRef, list[Pair]] = {}
    for near, far in (pair for pair in far_ends if pair in pairs):
        held.setdefault(near, []).extend([(near, far)] * (far.sym in placed))
    lost = list(lost)
    named = [r for r in lost if len(r.ends) > 1 or any(p in held for p in r.ends)]
    down = {p for r in named for p in r.ends}
    withheld = {p: r.net for r in lost for p in r.ends}
    fan_of = fan_pins(*fans)
    spent: dict[PinRef, str] = {}
    while True:  # a spent pin is no live partner: its lost pin's riders are named too, which can spend more; the set only grows
        groups = _joined((_grown(r, held, ink, down | spent.keys()), len(r.ends) > 1) for r in named)
        more = _spent(groups, withheld, (fan_of, ink), (far_ends, pairs))
        if more.keys() <= spent.keys():
            return groups, withheld | spent
        spent |= more


def _end(
    end: RefEnd, kept: Mapping[PinRef, int], down: AbstractSet[PinRef], gone: AbstractSet[Pair], named: AbstractSet[Pair] | None
) -> list[RefEnd]:
    """`end` asked again where it stands, from the ink its pins keep: each withheld pin of a bundle end alone, the pins that stand together.

    A pin-stood end holds no column or row. A stub end (`named` given) drops each far pin a group already names, and goes when that leaves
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
        far = at.far if named is None else tuple(f for f in at.far if not any((p, f) in named for p in (at.pin, *at.also)))
        if far or not at.far or named is None:
            out.append(replace(at, far=far))
    return out


def _poles(fan: Fan) -> dict[PinRef, int]:
    """The lane each pin of `fan` stands in (one lane when the fan is not a bundle)."""
    return {a.pin: a.pole if fan.bundled else 0 for a in fan.attached}


def _dead(fan: Fan, arrows: Sequence[Ref], piece_of: Mapping[str, tuple[int, int]], down: AbstractSet[PinRef]) -> set[tuple[int, int]]:
    """The (arrow, pole) pairs that die: a lane on one trunk with no standing pin and at most one arrow end there, to a fixed point.

    A lane between two arrow ends relays and stays (the KI-1122 witness).
    """
    pole = _poles(fan)
    standing: Counter[tuple[tuple[int, int | None], int]] = Counter(
        (piece_of[_key(a)], pole[a.pin]) for a in fan.attached if a.pin not in down and _key(a) in piece_of
    )
    ends = [(i, (e.page, e.row)) for i, r in enumerate(arrows) for e in r.ends[:2]]
    alive = {(i, pole.get(p, 0)) for i, r in enumerate(arrows) for e in r.ends[:2] for p in (e.pin, *e.also)}
    every, sites = set(alive), {(at, k) for i, at in ends for j, k in alive if j == i}
    while True:
        dead = set()
        for at, k in sites:
            touching = {i for i, there in ends if there == at and (i, k) in alive}
            if not standing[at, k] and len(touching) <= 1:
                dead |= {(i, k) for i in touching}
        if not dead:
            return every - alive
        alive -= dead


def _key(a: Attach) -> str:
    """The key of the column or block an attach stands in."""
    return a.column if a.column is not None else block_id("box", a.pin.sym)


def arrowed(plan: Iterable[Ref], fans: Iterable[Fan], pages: Sequence[PagePlan], down: AbstractSet[PinRef]) -> list[Ref]:
    """`plan` with each arrow end keeping the poles whose lane still stands on its trunk, a withheld pin's end standing at the live pin there.

    An arrow with an end left empty goes (R3551); an arrow whose page has no pin left is a reference to nothing (R3430 Q3, amended).
    """
    piece_of = {k: (pl.page, r) for pl in pages for r, row in enumerate(pl.rows) for k in (*row.columns, *row.blocks)}
    out = list(plan)
    for f in fans:
        idx = [i for i, r in enumerate(out) if r.kind is RefKind.ARROW and r.net == f.id]
        if not idx or not any(a.pin in down for a in f.attached):
            continue
        pole = _poles(f)
        dead = _dead(f, [out[i] for i in idx], piece_of, down)
        live = {(piece_of[_key(a)], pole[a.pin]): a.pin for a in f.attached if a.pin not in down and _key(a) in piece_of}
        for n, i in enumerate(idx):
            ends = [
                replace(e, pin=keep[0], also=tuple(keep[1:]))
                for e in out[i].ends
                if (
                    keep := list(
                        dict.fromkeys(
                            live.get(((e.page, e.row), pole.get(p, 0)), p) if p in down else p
                            for p in (e.pin, *e.also)
                            if (n, pole.get(p, 0)) not in dead
                        )
                    )
                )
            ]
            out[i] = replace(out[i], ends=tuple(ends) if len(ends) == len(out[i].ends) else ())
    return [r for r in out if r.ends]


def restood(
    plan: Iterable[Ref], down: AbstractSet[PinRef], groups: Iterable[Refused], gone: AbstractSet[Pair], ink: Collection[Pair]
) -> tuple[Ref, ...]:
    """`plan` with each stub or copy end at a withheld pin asked again where it stands, from the ink less `gone` (CL2).

    A stub end drops each far pin a group in `groups` already names, so a conductor a loss carries is named once (R2766 D).
    """
    kept = Counter(near for near, far in ink if (near, far) not in gone)
    named = {(a, b) for r in groups for a in r.ends for b in r.ends if a != b}
    out: list[Ref] = []
    for r in plan:
        again = r.kind in (RefKind.STUB, RefKind.COPY)
        ends = tuple(x for e in r.ends for x in _end(e, kept, down, gone, named if r.kind is RefKind.STUB else None)) if again else r.ends
        if ends:
            out.append(replace(r, ends=ends))
    return tuple(out)
