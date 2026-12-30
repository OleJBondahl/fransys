"""Stage 4, the cut: `cut_pages` puts the blocks on rows and pages (layout-0280).

The DP is `cut_dp`'s, the references and findings `cut_refs`'s, the tall-column fold `cut_tall`'s;
this module runs them and writes the page plans.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from itertools import combinations
from typing import TYPE_CHECKING

from .blocks_hints import gather_sheets, not_drawn, together_sets
from .blocks_members import make_env
from .cut_costs import boundaries, column_items, is_pair, positions
from .cut_dp import Cut, page_findings, pages
from .cut_drawn import homed
from .cut_ends import ref_pins, rows_of
from .cut_guard import unplaced
from .cut_ledger import account
from .cut_loss import arrowed
from .cut_measured import Measured, block_widths, measured_blocks, row_key
from .cut_pack import left_pack
from .cut_refs import across, joined_tags, on_pages, references, row_tags, spilled, tag_links, tag_once
from .cut_tall import split_tall
from .errors import NoPagePlanError
from .flow_values import CutResult
from .geometry import page_room
from .ref_ids import allotted
from .topology_elements import netted_pins
from .values import PagePlan, PageSpec, RefKind, RowPlan

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .blocks_members import Env
    from .cut_costs import Item
    from .cut_dp import Plan, RowState
    from .flow_values import BlockList, FlowGraph
    from .values import Finding, Options, PinRef, PlacementProblem, Ref


@dataclass(slots=True)
class Done:
    """What the cut has produced: the page plans, references, tags, findings and the page of each column."""

    pages: list[PagePlan]
    refs: list[Ref]
    tags: set[str]
    findings: list[Finding]
    where: dict[str, int]
    widths: dict[str, int] = field(default_factory=dict)
    height: tuple[Ref, ...] = ()  # the height cut's references


def cut_pages(
    blocks: BlockList,
    flow: FlowGraph,
    problem: PlacementProblem,
    options: Options,
    measured: Measured | None = None,
) -> CutResult:
    """The page plans, the planned references and the findings.

    measured (stage 7): reserves and block heights read off a placement, in place of estimates.
    """
    flow, blocks, folds = split_tall(flow, blocks, problem, options)
    done = Done([], [], set(), [], {}, height=folds)
    _cut_unit(blocks, (flow, problem, options), done, measured)
    for c in flow.columns:
        for cell in (cell for lane in c.lanes for cell in lane.cells):
            done.where.setdefault(cell.sym, done.where[c.id])
    where = done.where
    tagged = across(flow, where, problem.nets)
    flow = tag_links(flow, tagged)
    planned = joined_tags([*(on_pages(r, where) for r in folds), *done.refs, *spilled(blocks, flow, where, problem), *tagged])
    ledger = account(problem, flow, where, planned, done.pages)
    refs = arrowed([*ledger.planned, *ledger.refs], set(problem.facts.far_ends), ledger.carried)
    findings = (
        *done.findings,
        *unplaced(blocks, done.pages, problem.area.w - 2 * options.margin.w, options, done.widths),
    )
    return CutResult(
        PageSpec(
            tuple(done.pages),
            allotted(refs),
            findings,
            drawn=ledger.ink,
            carried=ledger.carried,
            leads=ledger.leads,
            unjoined=ledger.unjoined,
        ),
        flow,
        blocks,
        where=frozendict(where),
        row_tags=frozenset(done.tags),
    )


def _twin_places(at: Mapping[str, int], flow: FlowGraph, apart: tuple[frozenset[str], ...]) -> list[frozenset[int]]:
    """The positions each symbol and its repeats hold, which the cut keeps on two pages."""
    held = {cell.sym: at[c.id] for c in flow.columns for lane in c.lanes for cell in lane.cells}
    return [frozenset(held[s] for s in twins if s in held) for twins in apart]


def plan_unit(
    unit: BlockList,
    env: tuple[FlowGraph, PlacementProblem, Options],
    measured: Measured | None = None,
) -> tuple[Cut, Plan]:
    """The unit's DP input and its page plan."""
    flow, problem, options = env
    room = page_room(problem.area, options)
    together = together_sets(problem, options)
    unit = replace(unit, blocks=tuple(gather_sheets(unit.blocks, problem.hints.sheets, flow.columns, flow.stands)))
    seq = column_items(unit, flow, options, left_pack(unit, flow, problem, options, measured), (together, problem.hints.sheets))
    by_id = {b.id: b for b in unit.blocks}
    if measured:
        seq, by_id = measured_blocks(seq, by_id, measured)
    cut = Cut(
        seq,
        boundaries(seq, flow, by_id),
        by_id,
        room.w,
        room.h,
        options,
        measured.arrows if measured else {},
        measured.rows if measured else {},
        block_widths(unit.blocks, flow, problem, options, measured.arrows if measured else {}),
        _twin_places(positions(seq, by_id), flow, problem.hints.apart),
    )
    plan = pages(cut)
    if plan is None:
        msg = f"unit {problem.unit}: no page plan holds its blocks"
        raise NoPagePlanError(msg)
    return cut, plan


def _cut_unit(
    unit: BlockList,
    env: tuple[FlowGraph, PlacementProblem, Options],
    done: Done,
    measured: Measured | None = None,
) -> None:
    cut, plan = plan_unit(unit, env, measured)
    done.widths.update(cut.widths)
    first = len(done.pages) + 1
    page_of = {q: first + p for p, (i, k, _) in enumerate(plan) for q in range(i, k + 1)}
    done.pages.extend(_page_plans(cut, plan, first, make_env(*env)))
    net_of = netted_pins(env[1])
    pins = ref_pins(env[0], positions(cut.seq, cut.by_id), net_of)
    done.refs.extend(tag_once(references(cut, plan, (page_of, rows_of(plan)), pins, _carried(env[0], net_of, env[1])), env[0].fans))
    done.tags |= row_tags(cut, plan, env[0], done.height, env[1].symbols)
    done.findings.extend(page_findings(cut, plan, first, env[1].unit))
    final = [cut.by_id[b] for b in dict.fromkeys(it.block for it in cut.seq)]
    done.findings.extend(not_drawn(final, env[1].hints, {c.id: c for c in env[0].columns}))
    done.where.update({n: page_of[i] for n, i in positions(cut.seq, cut.by_id).items()})


def _carried(flow: FlowGraph, net_of: Mapping[PinRef, str], problem: PlacementProblem) -> dict[RefKind, list[tuple[PinRef, PinRef]]]:
    """The one home of each conductor: the trunk its net has, but a cross link where it ends at a pin off the trunk (R7523)."""
    fans = [f for f in flow.fans if not is_pair(f)]
    fanned, nets = {a.pin for f in fans for a in f.attached}, {n for f in fans for n in f.nets}
    linked = {frozenset(p) for ln in flow.cross_links for p in combinations([a.pin for a in ln.ends], 2) if not fanned.issuperset(p)}
    far, homes = problem.facts.far_ends, homed(problem, flow.fans, flow.cross_links, flow.columns)
    off = {p for p, home in zip(far, homes, strict=True) if frozenset(home) in linked}
    return {RefKind.TAG: [p for p in far if p in off or net_of.get(p[0]) not in nets], RefKind.ARROW: [p for p in far if p not in off]}


def _rows_of(seq: Sequence[Item], state: RowState, end: int) -> tuple[RowPlan, ...]:
    """The rows of a page, first to last, from its last row's state."""
    rows: list[RowPlan] = []
    st: RowState | None = state
    while st is not None:
        items = seq[st.start : end + 1]
        rows.append(RowPlan(*row_key(items)))
        end, st = st.start - 1, st.prev
    return tuple(reversed(rows))


def _drawn_groups(items: Sequence[Item], cut: Cut, env: Env) -> tuple[str, ...]:
    """The groups with ink on a page, in the authored order of `env.rank`: the symbols of its columns and each card's box at its first column.

    A group whose only symbols on the page are in `options.untitled` is left out (PAGE-TITLE, R3283), unless every symbol of the page is.
    """
    blocks = [cut.by_id[it.block] for it in items]
    boxes = [b.anchor for it, b in zip(items, blocks, strict=True) if b.anchor and (it.bare or it.column == b.columns[0])]
    cells = [c.sym for it in items if not it.bare for lane in env.columns[it.column].lanes for c in lane.cells]
    syms = (*boxes, *cells)
    groups = dict.fromkeys(env.syms[s].group for s in [s for s in syms if s not in env.options.untitled] or syms)
    return (*(g for g in env.rank if g in groups), *(g for g in groups if g and g not in env.rank))


def _page_plans(cut: Cut, plan: Plan, first: int, env: Env) -> list[PagePlan]:
    """A page's groups are those of every symbol drawn on it, in authored order (R1344, R1360, R1361)."""
    seq = cut.seq
    return [PagePlan(first + p, _rows_of(seq, state, k), _drawn_groups(seq[i : k + 1], cut, env)) for p, (i, k, state) in enumerate(plan)]
