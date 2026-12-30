"""Stage 1, topology: build_flow(problem, options) -> FlowGraph, from pins, nodes and nets."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import combinations
from typing import TYPE_CHECKING

from .cut_drawn import homed, lane_pairs
from .flow_values import BiasedEnd, Column, CrossLink, End, Fan, FlowGraph, Lane, tagged_pairs
from .geometry import column_extent, stack_lane
from .order import net_ranks, sym_ranks
from .series_tree import anchor_signs
from .topology_boxchain import box_chains
from .topology_chains import (
    Ends,
    Facts,
    MemberDraft,
    break_cycles,
    chains,
    fold_parallel,
    links_of,
    member_lanes,
)
from .topology_check import cell_findings
from .topology_elements import (
    Elem,
    NetEnd,
    elements,
    net_ends,
    netted_pins,
)
from .topology_hold import hold_cells
from .topology_lanes import lanes_of
from .topology_nets import Attached, FanEnv, cross_link, fans_split
from .topology_orient import orient_chains
from .topology_split import (
    check_acyclic,
    cut_nets,
    pieces,
    split_conflict_ends,
    split_fans,
)
from .topology_stand import box_stands
from .topology_tree import TreeFold, source_first, tree_folds, tree_member_lanes
from .values import Options, PinRef, PlacementProblem
lazy from .sym_values import Sym

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .topology_chains import Link
    from .topology_fans import LaneDraft, Slot
    from .values import Bundle


@dataclass(frozen=True, slots=True)
class ColumnEnv:
    """What column ends read: symbols, options, net to fan id, cross-linked nets, box pins."""

    syms: dict[str, Sym]
    options: Options
    fan_of_net: dict[str, str]
    cross_nets: set[str]
    attached: Attached
    net_of: dict[PinRef, str]
    ranks: tuple[dict[str, int], dict[str, int]]  # the symbols' and the nets'


def build_flow(problem: PlacementProblem, options: Options, loose: frozenset[str] = frozenset()) -> FlowGraph:
    """Pins, nodes and nets in; columns of lanes, fans, cross-links and biased ends out. A tag-pair net takes no fold (R6538)."""
    wired = netted_pins(problem)
    drawn = {s.id: s for s in problem.symbols}
    elems = {e.key: e for s in drawn.values() for e in elements(s, wired)}
    ends, folds, tree = _folded(problem, _ends_of(problem, wired, drawn, elems), elems, (drawn, options.wire_min, loose))
    ends, chain_lanes = box_chains(ends, drawn, options, problem.facts, frozenset(n.id for n in problem.nets if n.cut))
    facts = Facts(
        elems,
        drawn,
        ends,
        dict(wired),
        options.end_bias_weight,
        options.anchor_weight,
        options.boxpin_weight,
        options.flip_turn,
        options.card_edges[1],
        {net: b.id for net, b in _bundles(problem).items()},
        anchor_signs(problem.facts.series),
    )
    links = break_cycles(links_of(ends, elems, drawn, frozenset(n for n, b in _bundles(problem).items() if b.form in options.trunk_forms)), elems)
    lanes, slot, joins = _laid(links, (ends, folds, tree), facts, (options, chain_lanes))
    fans, cross, attached, tagged = fans_split(
        ends,
        links,
        FanEnv(
            slot,
            lanes,
            elems,
            drawn,
            _bundles(problem),
            options.bundle_direction,
            cut=frozenset(n.id for n in problem.nets if n.cut),
            tag_across=options.tag_across_body,
            flip_turn=options.flip_turn,
            drive=options.card_edges[1],
            wired=frozenset(p for pair in problem.facts.far_ends for p in pair),
        ),
    )
    cross = (*cross, *_join_links(joins, facts.net_of, lanes))
    env = ColumnEnv(
        drawn,
        options,
        *_nets_of(fans, cross),
        attached,
        facts.net_of,
        (sym_ranks(problem), net_ranks(problem)),
    )
    columns, fans, cross = _split_cycles(lanes, env, fans, cross, problem)
    order = tuple(sorted(drawn, key=lambda i: env.ranks[0][i]))
    flow = FlowGraph(
        columns,
        fans,
        _tagged(cross, problem, frozenset(homed(problem, fans, cross, columns))),
        tuple(BiasedEnd(s.id, p.id, p.end_rank) for s in (drawn[i] for i in order) for p in s.pins if p.end_bias),
        order,
        (*cell_findings(drawn, elems, columns), *tagged),
        frozenset(frozenset((a.sym, b.sym)) for a, b in joins),
        box_stands(problem, drawn, options, order),
    )
    return _unfolded(flow, problem, options, loose)


def _unfolded(flow: FlowGraph, problem: PlacementProblem, options: Options, loose: frozenset[str]) -> FlowGraph:
    """`flow`, or the flow built again while a fold joins a tag-pair net not yet in `loose` (R6538)."""
    joined = {e.net for c in flow.columns for e in (*c.heads, *c.feet) if e.is_join}
    more: set[str] = {c.net for c in flow.cross_links if c.tagged and c.net in joined} - loose
    return build_flow(problem, options, loose | more) if more else flow


def _tagged(cross: tuple[CrossLink, ...], problem: PlacementProblem, conductors: frozenset[tuple[PinRef, PinRef]]) -> tuple[CrossLink, ...]:
    """A link the router lost (`Net.tagged`, layout-0508) splits: its lost ends stay one link, its other conductors one a piece (R7523).

    The lost link is not `tagged`: the cut plans its pairs from `Net.tagged`, and a link's wire joins only the ends the cut's ink joins
    (layout-0634); only an across-body link is a tag pair never routed (layout-0440).
    """
    lost = tagged_pairs(problem.nets)
    out: list[CrossLink] = []
    for c in cross:
        mine = [t for n, t in lost if n == c.net and len(t & {a.pin for a in c.ends}) > 1]
        gone = frozenset().union(*mine)
        if not mine:
            out.append(c)
            continue
        out.append(replace(c, ends=tuple(a for a in c.ends if a.pin in gone)))
        pairs = [(a, b) for a, b in combinations(c.ends, 2) if not {(a.pin, b.pin), (b.pin, a.pin)}.isdisjoint(conductors)]
        out += [replace(c, ends=ends) for ends in pieces([(a, b) for a, b in pairs if not any({a.pin, b.pin} <= t for t in mine)])]
    return tuple(out)


def _laid(
    links: Mapping[str, Link],
    parts: tuple[Ends, Mapping[str, tuple[str, ...]], tuple[TreeFold, ...]],
    facts: Facts,
    more: tuple[Options, Sequence[LaneDraft]],
) -> tuple[list[LaneDraft], Slot, list[tuple[PinRef, PinRef]]]:
    """The chains oriented source first as lanes, then the members of folds and trees, boxes."""
    (ends, folds, tree), (options, chain_lanes) = parts, more
    paths = chains(links, facts.elems, _dealt(ends, folds, tree))
    oriented = orient_chains(paths, facts, together=options.bundle_direction)
    lanes, slot, joins = lanes_of(source_first(oriented, tree, facts), facts, options, _hubs_of(ends))
    joins = [(a, b) for a, b in joins if facts.net_of.get(a) in links]
    found = [*lanes, *_members((folds, tree), lanes, facts, options), *chain_lanes]
    hold_cells(found, tree)
    return found, slot, joins


def _join_links(joins: Sequence[tuple[PinRef, PinRef]], net_of: Mapping[PinRef, str], lanes: Sequence[LaneDraft]) -> tuple[CrossLink, ...]:
    """A join whose cells have no pin facing each other leaves the lane: its two pins are a cross-link for the router (layout-0482)."""
    return tuple(cross_link(n, [NetEnd(n, None, a, "bottom"), NetEnd(n, None, b, "top")], lanes) for a, b in joins if (n := net_of.get(a)))


def _bundles(problem: PlacementProblem) -> dict[str, Bundle]:
    return {n.id: n.bundle for n in problem.nets if n.bundle}


def _folded(
    problem: PlacementProblem,
    ends: Ends,
    elems: Mapping[str, Elem],
    sized: tuple[Mapping[str, Sym], int, frozenset[str]],
) -> tuple[Ends, dict[str, tuple[str, ...]], tuple[TreeFold, ...]]:
    """The ends without the series-parallel trees' joined poles, then without the folds' members."""
    ends, tree = tree_folds(problem.facts.series, ends, elems, sized)
    ends, folds = fold_parallel(ends, elems, (sized[0], sym_ranks(problem), problem.hints.sheet_call), sized[2])
    return ends, folds, tree


def _members(
    folds: tuple[Mapping[str, tuple[str, ...]], Sequence[TreeFold]],
    lanes: Sequence[LaneDraft],
    facts: Facts,
    options: Options,
) -> list[MemberDraft]:
    """The folds' member lanes, then the trees' joined lanes, which may join a member lane."""
    out = member_lanes(folds[0], lanes, facts, options)
    return [*out, *tree_member_lanes(folds[1], [*lanes, *out], facts, options)]


def _dealt(
    ends: Mapping[str, tuple[NetEnd, ...]],
    folds: Mapping[str, Sequence[str]],
    tree: Sequence[TreeFold],
) -> set[str]:
    """Elements that start no chain: through ends of fan nets and the members of a fold."""
    dealt = {e.elem or "" for es in ends.values() if len(es) > 1 for e in es if e.site == "through" and e.elem}
    return dealt | {m for ms in folds.values() for m in ms} | {m for f in tree for m in f.members}


def _hubs_of(ends: Mapping[str, tuple[NetEnd, ...]]) -> dict[PinRef, set[str]]:
    """Per pin of a fan net that is not a through end, the through ends the fan deals beside it."""
    hubs: dict[PinRef, set[str]] = {}
    for es in ends.values():
        through = {e.elem for e in es if e.site == "through" and e.elem}
        if len(es) > 1 and through:
            for e in es:
                if e.site != "through" and e.elem:
                    hubs.setdefault(e.pin, set()).update(through)
    return hubs


def _split_cycles(
    lanes: Sequence[LaneDraft], env: ColumnEnv, fans: tuple[Fan, ...], cross: tuple[CrossLink, ...], problem: PlacementProblem
) -> tuple[tuple[Column, ...], tuple[Fan, ...], tuple[CrossLink, ...]]:
    """Columns of the flow; a net that closes a y cycle leaves its fan and they are built again.

    First a fan's legs on its drivers' node leave it alone, as cross links (R418).
    """
    columns = _columns(lanes, env)
    fans, cross, weighed = split_conflict_ends(
        columns, fans, cross, (frozenset(homed(problem, fans, cross, columns)), lane_pairs(columns, env.net_of))
    )
    env = replace(env, cross_nets=_nets_of(fans, cross)[1])
    columns = _columns(lanes, env)
    cuts = cut_nets(columns, weighed, env.net_of, env.ranks)
    if cuts:
        fans, cross = split_fans(fans, cross, cuts, env.ranks[1])
        fan_of_net, cross_nets = _nets_of(fans, cross)
        attached = {k: v for k, v in env.attached.items() if env.net_of[v] not in cuts}  # a cut net's plumbed first leg goes with its fan
        columns = _columns(lanes, replace(env, fan_of_net=fan_of_net, cross_nets=cross_nets, attached=attached))
    check_acyclic(columns, fans)
    return columns, fans, cross


def _ends_of(
    problem: PlacementProblem,
    wired: Mapping[PinRef, str],
    drawn: Mapping[str, Sym],
    elems: Mapping[str, Elem],
) -> Ends:
    elem_of_pin = {PinRef(e.sym, p.id): e for e in elems.values() for p in drawn[e.sym].pins if e.form == "free" or p.id in (e.n_pin, e.s_pin)}
    live, ranks = set(wired.values()), sym_ranks(problem)
    ends: dict[PinRef, list[PinRef]] = {}
    for a, b in problem.facts.far_ends:
        ends.setdefault(a, []).append(b)
    far = {a: frozenset(found) for a, found in ends.items()}
    return {n.id: net_ends(n, elem_of_pin, drawn, far, ranks) for n in problem.nets if n.id in live}


def _nets_of(fans: tuple[Fan, ...], cross: tuple[CrossLink, ...]) -> tuple[dict[str, str], set[str]]:
    return {net: f.id for f in fans for net in f.nets}, {c.net for c in cross}


def _columns(lanes: Sequence[LaneDraft], env: ColumnEnv) -> tuple[Column, ...]:
    syms = env.syms
    by_col: dict[str, list[LaneDraft]] = defaultdict(list)
    for lane in lanes:
        by_col[lane.column].append(lane)
    out = []
    for col, drafts in by_col.items():
        drafts.sort(key=lambda d: d.index)
        heads = tuple(_end(d, 0, env, env.attached.get((col, d.index, "head")), i) for i, d in enumerate(drafts))
        feet = tuple(_end(d, -1, env, env.attached.get((col, d.index, "foot")), i) for i, d in enumerate(drafts))
        lanes_v = tuple(Lane(tuple(d.cells), d.offset) for d in drafts)
        column = build_column(col, lanes_v, (heads, feet), syms, env.options)
        out.append(replace(column, hops=drafts[0].hops))
    return tuple(sorted(out, key=lambda c: env.ranks[0][c.lanes[0].cells[0].sym]))


def build_column(
    col_id: str,
    lanes: tuple[Lane, ...],
    ends: tuple[tuple[End, ...], tuple[End, ...]],
    syms: Mapping[str, Sym],
    options: Options,
) -> Column:
    """The one home of a column's height and width: stages 1 and 4 build every column here."""
    height = max(stack_lane(syms, ln.cells, options)[1] for ln in lanes)
    left, right = column_extent(syms, lanes)
    return Column(col_id, lanes, ends[0], ends[1], height, right - left)


def _end(d: LaneDraft, which: int, env: ColumnEnv, box_pin: PinRef | None, lane: int) -> End:
    if isinstance(d, MemberDraft):
        return d.ends[which]
    cell = d.cells[which]
    pin_id = cell.top_pin if which == 0 else cell.bottom_pin
    if pin_id is None:
        return End("open")
    pin = next(p for p in env.syms[cell.sym].pins if p.id == pin_id)
    ref = PinRef(cell.sym, pin_id)
    net = env.net_of.get(ref)
    if pin.end_bias:
        return End("biased", None, ref)
    if box_pin is not None:
        return End("boxpin", net, box_pin, fan=env.fan_of_net.get(env.net_of.get(box_pin)), lane=lane)
    if net in env.fan_of_net:
        return End("fan", net, ref, fan=env.fan_of_net[net])
    return End("crosslink", net, ref) if net in env.cross_nets else End("open", net, ref)
