"""Stage 1, part 1: elements of a symbol and the ends of a net, read from pins and nodes only."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from fransys_model.kernel import natural_key

from .values import Net, Pin, PinRef, PlacementProblem
lazy from .sym_values import Sym

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet


@dataclass(frozen=True, slots=True)
class Elem:
    """One placeable thing in a lane: a pin pair (n and s), a free-sided symbol, or a single pin."""

    key: str
    sym: str
    form: str
    n_pin: str | None
    s_pin: str | None


@dataclass(frozen=True, slots=True)
class NetEnd:
    """How a net meets an element: top (its n pin), bottom (its s pin), side, through, or boxpin."""

    net: str
    elem: str | None
    pin: PinRef
    site: str
    far: frozenset[PinRef] = frozenset()


def is_free_sided(sym: Sym) -> bool:
    """T2: all pins one node, so a wire may leave from any of them."""
    return len(sym.nodes) == 1 and len(sym.pins) > 1


def netted_pins(problem: PlacementProblem) -> dict[PinRef, str]:
    """Pin to net, for every net it is given: a net end alone on its symbol set is a net end too."""
    return {ref: net.id for net in problem.nets for ref in net.pins}


def connected(sym: Sym, wired: Mapping[PinRef, str]) -> list[Pin]:
    """The pins that carry a net or an end bias; a symbol with none is placed by all its pins."""
    used = [p for p in sym.pins if p.end_bias != 0 or PinRef(sym.id, p.id) in wired]
    return used or list(sym.pins)


def elements(sym: Sym, wired: Mapping[PinRef, str]) -> tuple[Elem, ...]:
    """Pin pairs join a connected N pin with a connected S pin at one dx; the rest are singles."""
    if sym.box is not None:
        return ()
    pins = connected(sym, wired)
    if is_free_sided(sym):
        n = next((p.id for p in sym.pins if p.side == "N"), None)
        s = next((p.id for p in sym.pins if p.side == "S"), None)
        return (Elem(f"{sym.id}#0", sym.id, "free", n, s),)
    return _poles_and_singles(sym, pins)


def _poles_and_singles(sym: Sym, pins: Sequence[Pin]) -> tuple[Elem, ...]:
    norths = {p.dx: p for p in pins if p.side == "N"}
    souths = {p.dx: p for p in pins if p.side == "S"}
    out: list[Elem] = []
    used: set[str] = set()
    for i, dx in enumerate(sorted(set(norths) & set(souths))):
        out.append(Elem(f"{sym.id}#{i}", sym.id, "pole", norths[dx].id, souths[dx].id))
        used.update((norths[dx].id, souths[dx].id))
    for p in sorted(pins, key=lambda p: natural_key(p.id)):
        if p.id not in used:
            n, s = (p.id, None) if p.side == "N" else (None, p.id)
            out.append(Elem(f"{sym.id}@{p.id}", sym.id, "single", n, s))
    return tuple(out)


def net_ends(
    net: Net, elem_of_pin: Mapping[PinRef, Elem], syms: Mapping[str, Sym], far_ends: Mapping[PinRef, frozenset[PinRef]], ranks: Mapping[str, int]
) -> tuple[NetEnd, ...]:
    """The ends of one wiring net; a free element with both pins on it is one through end.

    An end's `far` is the net pins its conductors reach, from `far_ends` (a through end: all its symbol's pins; with one pin on the net: `_lone`).
    A pole with both pins on the net is a short: each pin is its own end. A linked pole stands between two nets (R2071).
    """
    seen: set[str] = set()
    out: list[NetEnd] = []
    on_net = dict.fromkeys(r for r in net.pins if r.sym in syms).keys()
    for ref in sorted(on_net, key=lambda r: (ranks[r.sym], _undrawn(r, elem_of_pin, far_ends, on_net), natural_key(r.pin))):
        if syms[ref.sym].box is not None:
            out.append(NetEnd(net.id, None, ref, "boxpin"))
            continue
        elem = elem_of_pin.get(ref)
        folds = elem is not None and _folds(elem, on_net)
        if elem is None or (elem.key in seen and (folds or elem.form == "free")):
            continue
        seen.add(elem.key)
        role = _role(elem, ref, syms[ref.sym], folds=folds, cut=ref in {c.pin for c in net.cut})
        own = (ref,) if role != "through" or _lone(elem, ref, far_ends, on_net) else [p for p in on_net if p.sym == ref.sym] if folds else ()
        out.append(NetEnd(net.id, elem.key, ref, role, frozenset(f for p in own for f in far_ends.get(p, ())) & on_net))
    return _series(tuple(out), net, elem_of_pin, syms, far_ends)


def _series(
    ends: tuple[NetEnd, ...], net: Net, elem_of_pin: Mapping[PinRef, Elem], syms: Mapping[str, Sym], far_ends: Mapping[PinRef, frozenset[PinRef]]
) -> tuple[NetEnd, ...]:
    """Two folded ends alone on a net that stays in the set are a series: the later element stands under the earlier (R7280 addition 1).

    No series takes a pin whose conductor leaves the set; the earlier gives its upper pin where its lower one leaves: it turns to its cable (R7400).
    """
    match ends:
        case [a, b] if not net.cut and all(e.site == "through" and _folds(elem_of_pin[e.pin], frozenset(net.pins)) for e in ends):
            leaving = {pin for pin, far in far_ends.items() if any(f.sym not in syms for f in far)}
            upper, lower = elem_of_pin[a.pin], elem_of_pin[b.pin]
            turned = PinRef(upper.sym, upper.s_pin or "") in leaving
            foot, head = PinRef(upper.sym, (upper.n_pin if turned else upper.s_pin) or ""), PinRef(lower.sym, lower.n_pin or "")
            return ends if leaving & {foot, head} else (replace(a, pin=foot, site="bottom"), replace(b, pin=head, site="top"))
    return ends


def _folds(elem: Elem, on_net: AbstractSet[PinRef]) -> bool:
    """Both pins of a free element are on the net."""
    if elem.form != "free" or elem.n_pin is None or elem.s_pin is None:
        return False
    return {PinRef(elem.sym, elem.n_pin), PinRef(elem.sym, elem.s_pin)} <= on_net


def _undrawn(ref: PinRef, elem_of_pin: Mapping[PinRef, Elem], far_ends: Mapping[PinRef, frozenset[PinRef]], on_net: AbstractSet[PinRef]) -> bool:
    """A folded element's pin that sorts after its sibling because only the sibling's conductor reaches another symbol on the net (R5571)."""
    if (elem := elem_of_pin.get(ref)) is None or not _folds(elem, on_net):
        return False
    reaches = {p for p in on_net if p.sym == ref.sym and any(f.sym != ref.sym for f in far_ends.get(p, frozenset()) & on_net)}
    return len(reaches) == 1 and ref not in reaches


def _lone(elem: Elem, ref: PinRef, far_ends: Mapping[PinRef, frozenset[PinRef]], on_net: AbstractSet[PinRef]) -> bool:
    """A free element on the net by its foot pin only, with one conductor there: it reaches by it, over a trunk. Any other one-pin end is a leaf."""
    return ref.pin == elem.s_pin and sum(p.sym == ref.sym for p in on_net) == 1 and len(far_ends.get(ref, frozenset()) & on_net) == 1


def _role(elem: Elem, ref: PinRef, sym: Sym, *, folds: bool, cut: bool) -> str:
    """A folded element is a through end, so is a free one whose net stays in the set; the rest end at their pin."""
    if folds or (elem.form == "free" and not cut):
        return "through"
    side = next(p.side for p in sym.pins if p.id == ref.pin)
    if side == "N":
        return "top"
    if side == "S":
        return "bottom"
    return "side"
