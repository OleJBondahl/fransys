"""Stage 1, part 5: leftover nets become attachments, fans (one per bundle) or cross-links."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
from functools import partial
from typing import TYPE_CHECKING

from .flow_values import Attach, CrossLink, Fan
from .net_keys import is_lone_cut
from .topology_fans import PAIR, Att, FanDraft, LaneDraft, Slot, attached_pin, classify, deal, own_wired, plumbed, resolve, turn_hubs
from .values import Finding, PinRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .sym_values import Sym
    from .topology_chains import Link
    from .topology_elements import Elem, NetEnd
    from .values import Bundle, Orientation, Side

MIN_ATTS = 2

Parts = dict[str, list[tuple[int, str, FanDraft]]]
Attached = dict[tuple[str, int, str], PinRef]
Held = dict[tuple[str, int, str], tuple[str, tuple["NetEnd", ...]]]
Placed = tuple[tuple[Fan, ...], Attached, Held]  # the fans and attachments, by lane slot


@dataclass(frozen=True, slots=True)
class FanEnv:
    """What the fan stage reads: lane slots, lanes, elements, symbols, and net id to bundle."""

    slot: Slot
    lanes: list[LaneDraft]
    elems: dict[str, Elem]
    syms: dict[str, Sym]
    bundle_of: dict[str, Bundle]
    one_side: bool = False  # Options.bundle_direction: a bundle's box takes one side
    apart: frozenset[str] = frozenset()  # symbols dealt to their own column, not a leg lane
    cut: frozenset[str] = frozenset()  # nets with an end outside the set: a bundled one fans alone
    tag_across: bool = False  # Options.tag_across_body: a pin on the other side of the column's body is a tag pair
    flip_turn: Orientation = field(kw_only=True)  # Options.flip_turn: the turn of a flipped cell
    wired: AbstractSet[PinRef] = frozenset()  # pins with a conductor
    drive: Side = field(kw_only=True)  # the foot of Options.card_edges: a box pin on it drives its net (R2761)


def fans_of(
    ends_by_net: Mapping[str, tuple[NetEnd, ...]], links: Mapping[str, Link], env: FanEnv
) -> tuple[tuple[Fan, ...], tuple[CrossLink, ...], Attached, tuple[Finding, ...]]:
    """Leftover nets: box-pin attachments, fans with dealt hubs, bundles folded, or cross-links; a tag pair is a finding."""
    parts: Parts = {}
    cross: list[tuple[str, list[NetEnd], tuple[str, ...]]] = []
    attached: Attached = {}
    held: Held = {}  # the net and ends of each attachment
    for net in (n for n in ends_by_net if n not in links):
        ends = ends_by_net[net]
        key, pin, onward = _attach(net, ends, env)
        if pin is not None and key is not None:
            attached[key], held[key] = pin, (net, ends)
            cross.extend(onward)
        else:
            cross.extend(_net_cross(net, ends, parts, env))
    fans = tuple(_fan(_merged(key, items, one_side=env.one_side)) for key, items in parts.items())
    fans, attached, held = _stood_under(fans, attached, held, ends_by_net, env)
    wires, attached, found = _links(cross, attached, held, env)
    return fans, wires, attached | plumbed(fans, attached, env.syms, env.drive), found


def _stood_under(fans: tuple[Fan, ...], attached: Attached, held: Held, ends_by_net: Mapping[str, tuple[NetEnd, ...]], env: FanEnv) -> Placed:
    """The first leg of each fan stands in the lane of its first driver, under it, whatever else joins there (PARALLEL-FIRST-PLUMB)."""
    for i, net in [(i, net) for i, fan in enumerate(fans) if not fan.bundled for net in fan.nets]:
        pair = _pair(fans[i], net, ends_by_net[net], env, attached)
        if pair and not all(any(k[0] == ln.column for k in attached) for ln in pair):  # one column takes no box pin at both ends
            above, below = pair
            fans = tuple(_moved(f, below, above) for f in fans)
            attached = {_slot(k, below, above): v for k, v in attached.items()}
            held = {_slot(k, below, above): v for k, v in held.items()}
            above.cells.extend(below.cells)
            env.lanes[:] = [ln for ln in env.lanes if ln is not below]
    return fans, attached, held


def _moved(fan: Fan, old: LaneDraft, new: LaneDraft) -> Fan:
    """The fan with each attachment of lane `old` under the cells `new` holds."""
    at = partial(_under, old=old, new=new)
    return replace(fan, drivers=tuple(map(at, fan.drivers)), legs=tuple(map(at, fan.legs)), head=fan.head and at(fan.head))


def _under(a: Attach, old: LaneDraft, new: LaneDraft) -> Attach:
    return replace(a, column=new.column, lane=new.index, cell=a.cell + len(new.cells)) if (a.column, a.lane) == (old.column, old.index) else a


def _slot(key: tuple[str, int, str], old: LaneDraft, new: LaneDraft) -> tuple[str, int, str]:
    return (new.column, new.index, key[2]) if key[:2] == (old.column, old.index) else key


def _pair(fan: Fan, net: str, ends: tuple[NetEnd, ...], env: FanEnv, attached: Attached) -> tuple[LaneDraft, LaneDraft] | None:
    """The first driver's lane and the first leg's, each the one lane of its column; None when the leg stays in its own."""
    over = {e.pin for e in ends if e.site in {"bottom", "boxpin"}}  # a terminal none of them feeds is above, one they feed is wire
    over |= {e.pin for e in ends if e.site == "through" and e.far and not e.far & over}
    above = next((a for a in fan.drivers if a.net == net and a.column is not None and a.pin in over), None)
    under = next((a for a in fan.legs if a.net == net and a.pin not in over), None)
    if above is None or under is None or under.column in (None, above.column) or under.cell:
        return None
    # pack.placed_columns turns a column hung by its head from another edge than the foot; a leg under it stands on its head
    if (
        len(over) > 1
        and sum(e.site == "top" for e in ends) > 1
        and any(k[0] == above.column and k[2] == "head" and _side(env.syms, p) != env.drive for k, p in attached.items())
    ):
        return None
    lanes = {id(ln): ln for ln in (*(s for s, _ in env.slot.values()), *env.lanes)}.values()
    (top, *more), (tail, *rest) = ([ln for ln in lanes if ln.column == a.column] for a in (above, under))
    return None if more or rest or above.cell != len(top.cells) - 1 or {c.sym for c in top.cells} & {c.sym for c in tail.cells} else (top, tail)


def _attach(
    net: str, ends: tuple[NetEnd, ...], env: FanEnv
) -> tuple[tuple[str, int, str] | None, PinRef | None, list[tuple[str, list[NetEnd], tuple[str, ...]]]]:
    """The lane face a net attaches at, its box pin, and the wire on from the other face.

    For a through between a box pin and a pin that no lane heads (R6520).
    """
    others = [e for e in ends if e.site != "through"]
    through = [e for e in ends if e.site == "through"]
    boxes = [e for e in others if env.syms[e.pin.sym].box is not None]
    headed = any(env.slot.get((e.elem or "", e.pin.pin), ("", ""))[1] == "head" for e in others)  # the lanes seat stands a through over a head
    if len(others) != PAIR or len(through) != 1 or not boxes or headed or through[0].far != {e.pin for e in others}:
        pin = attached_pin(ends)
        return (None if pin is None else _attach_key(net, ends, env)), pin, []
    _lane_through(net, ends, env)
    elem = env.elems[through[0].elem or ""]
    lane = env.slot[elem.key, elem.n_pin or ""][0]
    first, other = others
    if first not in boxes or (other in boxes and _side(env.syms, first.pin) != env.drive):  # a box pin holds the column, the driving one
        first, other = other, first
    foot = replace(through[0], pin=PinRef(elem.sym, elem.s_pin or ""))
    return (lane.column, lane.index, "head"), first.pin, [(net, [foot, other], ())]


def _net_cross(net: str, ends: tuple[NetEnd, ...], parts: Parts, env: FanEnv) -> list[tuple[str, list[NetEnd], tuple[str, ...]]]:
    """The cross entries of a net that is no attachment: one cross-link, or, when it fans, a join for each own-wired end."""
    if (split := _spans(ends, env.syms) if env.tag_across else ()) or not _fan_net(net, ends, parts, env):
        _lane_through(net, ends, env)
        return [(net, list(ends), split)]
    return [(net, [own, mate], ()) for own, mate in own_wired(ends)]


def _links(
    cross: Sequence[tuple[str, Sequence[NetEnd], tuple[str, ...]]],
    attached: Attached,
    held: Mapping[tuple[str, int, str], tuple[str, Sequence[NetEnd]]],
    env: FanEnv,
) -> tuple[tuple[CrossLink, ...], Attached, tuple[Finding, ...]]:
    """The cross-links, then a tagged one for each attachment across its body, which leaves `attached`.

    Each box with a tagged net gets one TAG_ACROSS_BODY finding: the one place that decides the tag pair says so.
    """
    apart = _across(attached, held, env.syms) if env.tag_across else []
    wires = tuple(cross_link(net, ends, env.lanes, tagged=bool(split)) for net, ends, split in cross)
    tags = tuple(cross_link(*held[key], env.lanes, tagged=True) for key in apart)
    boxes = dict.fromkeys([*(b for _, _, split in cross for b in split), *(attached[k].sym for k in apart)])
    found = tuple(Finding("TAG_ACROSS_BODY", f"{b.partition(' ')[0]}: a net between its halves is drawn as a tag pair", None, b) for b in boxes)
    return (*wires, *tags), {k: v for k, v in attached.items() if k not in apart}, found


def _side(syms: Mapping[str, Sym], pin: PinRef) -> str:
    """The side of its body a box pin stands on."""
    return next(p.side for p in syms[pin.sym].pins if p.id == pin.pin)


def _terminal(ends: Sequence[NetEnd], syms: Mapping[str, Sym]) -> bool:
    """Whether the net has a terminal end: a terminal copies per page, never a tag (TERMINAL-COPIES)."""
    return any(syms[e.pin.sym].in_row for e in ends)


def _spans(ends: Sequence[NetEnd], syms: Mapping[str, Sym]) -> tuple[str, ...]:
    """The bodies whose box pins this terminal-free net holds on both sides: it is no wire round the body."""
    if _terminal(ends, syms):
        return ()
    sides: dict[str, set[str]] = {}
    for e in (e for e in ends if e.elem is None):  # a box pin stands in no element
        sides.setdefault(e.pin.sym, set()).add(_side(syms, e.pin))
    return tuple(box for box, s in sides.items() if len(s) > 1)


def _across(
    attached: Attached, held: Mapping[tuple[str, int, str], tuple[str, Sequence[NetEnd]]], syms: Mapping[str, Sym]
) -> list[tuple[str, int, str]]:
    """The terminal-free attachments whose box pin stands on the other side of its body than the column's first one.

    The first is the head's, then the foot's, in lane order (pack.attachments): the column hangs
    from it, so a pin on the opposite side is met by a tag pair, not a wire round the body.
    """
    first: dict[tuple[str, str], str] = {}
    out = []
    for where in ("head", "foot"):
        for key in (k for k in attached if k[2] == where):
            pin = attached[key]
            if first.setdefault((key[0], pin.sym), _side(syms, pin)) != _side(syms, pin) and not _terminal(held[key][1], syms):
                out.append(key)
    return out


def _attach_key(net: str, ends: tuple[NetEnd, ...], env: FanEnv) -> tuple[str, int, str] | None:
    """The lane slot of the end that is no box pin: (column, index, head or foot); None when its pin faces away, a cross-link reaches it."""
    _lane_through(net, ends, env)
    end = next(e for e in ends if e.site != "boxpin")
    hit = env.slot.get((end.elem or "", env.elems[end.elem or ""].n_pin or "" if end.site == "through" else end.pin.pin))
    if hit is not None and end.site == "through":  # each face of a terminal has the side of its own pin (R6422)
        return (hit[0].column, hit[0].index, "head" if end.pin.pin == env.elems[end.elem or ""].n_pin else "foot")
    return None if hit is None else (hit[0].column, hit[0].index, hit[1])


def _lane_through(net: str, ends: tuple[NetEnd, ...], env: FanEnv) -> None:
    """A through end wired to another end stands in a lane of its own, whatever its net becomes (RL-W2, layout-0486)."""
    through = next((e for e in ends if e.site == "through"), None)
    pin = next((e.pin for e in ends if e.site != "through"), None)
    if through is None or pin is None or (key := (through.elem or "", env.elems[through.elem or ""].n_pin or "")) in env.slot:
        return  # an element stands once, keyed by its n pin whichever pin its nets use
    made = deal(FanDraft("f:x", [net], [Att(None, "boxpin", pin)], []), [through], env.elems, "c:", env.apart)
    env.lanes.extend(made)
    env.slot[key] = (made[0], "head" if through.pin.pin == key[1] else "foot")


def fans_split(
    ends_by_net: Mapping[str, tuple[NetEnd, ...]], links: Mapping[str, Link], env: FanEnv
) -> tuple[tuple[Fan, ...], tuple[CrossLink, ...], Attached, tuple[Finding, ...]]:
    """`fans_of` with the symbols a trial deal splits over two columns dealt apart (R283)."""
    return fans_of(ends_by_net, links, replace(env, apart=_split_symbols(ends_by_net, links, env)))


def _split_symbols(ends_by_net: Mapping[str, tuple[NetEnd, ...]], links: Mapping[str, Link], env: FanEnv) -> frozenset[str]:
    """Symbols a trial deal puts in two columns, by lane index: they take their own (R283)."""
    if len({e.sym for e in env.elems.values()}) == len(env.elems):
        return frozenset[str]()
    slot, lanes = deepcopy((env.slot, env.lanes))
    fans_of(ends_by_net, links, replace(env, slot=slot, lanes=lanes))
    cols: dict[str, set[str]] = {}
    for lane in lanes:
        for c in lane.cells:
            cols.setdefault(c.sym, set()).add(lane.column)
    return frozenset(sym for sym, homes in cols.items() if len(homes) > 1)


def _facing(ends: Sequence[NetEnd], elems: Mapping[str, Elem]) -> dict[str, str]:
    """The pin each free-sided through end meets its net on (any pin may leave, so the cell turns to it)."""
    return {e.pin.sym: e.pin.pin for e in ends if e.site == "through" and e.elem and elems[e.elem].form == "free"}


def _fan_net(net: str, ends: tuple[NetEnd, ...], parts: Parts, env: FanEnv) -> bool:
    """Deal one net into its fan with its lane index (a bundle shares a fan); False: cross-link."""
    own = {id(e): e.pin for e, _ in own_wired(ends)}  # an own-wired end is joined to its mate, never a trunk attachment
    drivers, legs, throughs, is_cross = classify(tuple(e for e in ends if id(e) not in own), env.slot, env.syms, env.drive)
    bundle = env.bundle_of.get(net)
    # R499: the one cut end of a bundled net is a lane of its bundle's fan
    alone = bundle is not None and is_lone_cut(is_cut=net in env.cut, pin_count=len(ends))
    if is_cross or len(drivers) + len(legs) + len(throughs) < (1 if alone else MIN_ATTS):
        return False
    key = bundle.id if bundle else net
    one = FanDraft(f"f:{key}", [net], drivers, legs, tied={e.pin for e in ends if len({p.sym for p in e.far.difference(own.values())}) > 1})
    rest = _stand_hubs(one, ends, env)
    env.lanes.extend(deal(one, rest, env.elems, "c:", env.apart))
    turn_hubs(one, _facing(ends, env.elems), env.flip_turn, env.wired)
    _register_hubs(one, rest, env)
    one.drivers = [replace(a, net=net) for a in one.drivers]  # each attach carries its net
    one.legs = [replace(a, net=net) for a in one.legs]
    parts.setdefault(key, []).append((bundle.pole if bundle else 0, net, one))
    return True


def _stand_hubs(one: FanDraft, ends: tuple[NetEnd, ...], env: FanEnv) -> list[NetEnd]:
    """Through elements with no cell yet; one already standing is a leg when the net uses its top pin, else this net's driver at the pin it uses.

    One that ends a lane at this net's own pin is the driver there, whichever pin is its top (R5523).
    """
    rest: list[NetEnd] = []
    for e in ends:
        if e.site != "through" or not e.elem:
            continue
        hit = env.slot.get((e.elem, env.elems[e.elem].n_pin or ""))
        if hit is None and (foot := env.slot.get((e.elem, e.pin.pin))) is not None and foot[1] == "foot":
            one.drivers.append(Att(foot[0], "foot", e.pin))
        elif hit is None:
            rest.append(e)
        elif hit[0].cells[0].top_pin == e.pin.pin:
            one.legs.append(Att(hit[0], "head"))
        else:
            one.drivers.append(Att(hit[0], "hub-head", e.pin))
    return rest


def _register_hubs(one: FanDraft, throughs: Sequence[NetEnd], env: FanEnv) -> None:
    """Record the lane each dealt through element heads, so its later nets find it: an element stands once."""
    by_cell = {(env.elems[t.elem or ""].sym, env.elems[t.elem or ""].n_pin): t.elem or "" for t in throughs}
    for att in one.legs:
        if not (att.lane and att.lane.cells):
            continue
        c = att.lane.cells[0]
        if t := by_cell.get((c.sym, c.top_pin)) or by_cell.get((c.sym, c.bottom_pin)):  # a turned hub shows its n pin below
            env.slot.setdefault((t, env.elems[t].n_pin or ""), (att.lane, "head"))


def _merged(key: str, parts: Sequence[tuple[int, str, FanDraft]], *, one_side: bool) -> FanDraft:
    """One fan from its nets: hub from the first net that has one; nets, drivers and legs by lane index, then in the order given (layout-0465).

    The caller's poles may skip an index; the fan has one lane per pole in use (BUNDLE).
    """
    # nets[j] is the net of lane j: the lane lines and drops name their nets by it.
    by_id = list(parts)
    ordered = sorted(by_id, key=lambda p: p[0])
    lane_of = {pole: i for i, pole in enumerate(dict.fromkeys(p for p, _, _ in ordered))}
    by_id = [(lane_of[pole], net, one) for pole, net, one in by_id]
    by_pole = [(lane_of[pole], net, one) for pole, net, one in ordered]
    parts = by_pole
    leg_box = _box_sides(by_pole) if one_side and len(parts) > 1 else {}
    ends = [(pole, a, leg) for pole, _, one in by_pole for a, leg in _sided(one, leg_box)]
    drivers = [replace(a, pole=pole) for pole, a, leg in ends if not leg]
    legs = [replace(a, pole=pole) for pole, a, leg in ends if leg]
    hub = next((one.hub for _, _, one in by_id if one.hub), None)
    nets = [net for _, net, _ in by_pole]
    return FanDraft(f"f:{key}", nets, drivers, legs, hub, len(lane_of))


def _box_sides(by_pole: Sequence[tuple[int, str, FanDraft]]) -> dict[str, bool]:
    """Box symbol to whether it is a bundle leg, by its lowest lane index (BUNDLE)."""
    out: dict[str, bool] = {}
    for _, _, one in by_pole:
        for a, leg in _sided(one, {}):
            if box := _box_of(a):
                out.setdefault(box, leg)
    return out


def _box_of(a: Att) -> str | None:
    """The box symbol an end attaches to, or None when the end is not on a box pin."""
    return a.pin.sym if a.where == "boxpin" and a.pin else None


def _sided(one: FanDraft, leg_box: Mapping[str, bool]) -> list[tuple[Att, bool]]:
    """Each end of a net with whether it is a leg; a bundle's box pins take the box's one side."""
    both = [*((a, False) for a in one.drivers), *((a, True) for a in one.legs)]
    return [(a, leg_box.get(box, leg) if (box := _box_of(a)) else leg) for a, leg in both]


def _fan(d: FanDraft) -> Fan:
    """The trunk lies above the legs; a fan whose only leg is a hub under a driver lies below."""
    side = "above" if any(a.where in ("head", "after-hub", "boxpin") for a in d.legs) else "below"
    drivers = tuple(resolve(a) for a in d.drivers)
    legs = tuple(resolve(a) for a in d.legs)
    head = drivers[0] if len(drivers) == 1 else None  # the head policy, made once here
    return Fan(d.id, tuple(d.nets), drivers, legs, d.hub, d.lanes, side, head=head)


def cross_link(net: str, ends: Sequence[NetEnd], lanes: Sequence[LaneDraft], *, tagged: bool = False) -> CrossLink:
    """The net as a wire between its ends: a lane cell, or a box pin; `tagged`: a tag pair instead."""
    where = {c.sym: (lane.column, lane.index, i) for lane in lanes for i, c in enumerate(lane.cells)}
    out = []
    for e in ends:
        col, lane_index, cell = where.get(e.pin.sym, (None, 0, 0))
        out.append(resolve(Att(None, "boxpin", e.pin, net=net)) if col is None else Attach(col, lane_index, cell, e.pin, net=net))
    return CrossLink(net, tuple(out), tagged)
