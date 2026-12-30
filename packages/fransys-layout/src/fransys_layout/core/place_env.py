"""What one page's x and y need: its plan, placed columns, blocks and the cut's facts."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from .cut_drawn import cut_splits, cut_stands
from .cut_end_rooms import lane_step
from .errors import CoreError
from .geometry import union
from .hang_build import fold_page, page_owners
from .pack import Attached, Faces, PlacedColumn, attachments, placed_columns
from .ref_kind import kind_of
from .values import PinRef, RefKind

if TYPE_CHECKING:
    from collections.abc import Container, Mapping

    from .flow_values import Block, Column, CutResult, Fan, FlowGraph
    from .hangings import Hanging
    from .sym_values import Sym
    from .values import Box, Leg, Options, Orientation, PagePlan, PlacementProblem, Ref

    # what every page of one cut shares: the attachments, `cut_stands` and `cut_splits`
    type _Shared = tuple[Attached, Mapping[PinRef, Mapping[Orientation, PinRef | None]], Mapping[PinRef, Mapping[Orientation, Leg]]]


@dataclass(frozen=True, slots=True)
class PageEnv:
    """Everything a page's x and y read, so no function takes more than five parameters."""

    plan: PagePlan
    pcs: Mapping[str, PlacedColumn]
    blocks: Mapping[str, Block]
    attach: Attached
    syms: Mapping[str, Sym]
    options: Options
    flow: FlowGraph
    problem: PlacementProblem
    columns: Mapping[str, Column]
    fans: Mapping[str, Fan]
    refs: tuple[Ref, ...] = ()
    pitches: Mapping[str, int] = field(default_factory=dict)  # fan id -> the y between its lanes (`lane_step`)
    reserves: Mapping[tuple[str, str], int] = field(default_factory=dict)
    under: frozenset[tuple[str, str, str]] = frozenset()  # (fan, card, pin): an anchored pin the fan's trunk runs over (R510)
    hangings: Mapping[tuple[str, str, Orientation], tuple[Hanging, ...]] = field(
        default_factory=dict
    )  # (symbol, pin, orientation) -> the boxes the page draws at that pin; the fold reads them
    row_tags: frozenset[str] = frozenset()  # fan ids a row, page or height cut wraps: no trunk (layout-0529)
    split_boxes: Mapping[tuple[str, str], Box] = field(default_factory=dict)  # `_split_boxes`
    bare: Mapping[str, Sym] = field(default_factory=dict)  # the symbols before the fold: a Placed shows their footprints, no hanging in them
    wraps: Mapping[str, tuple[tuple[int, int], ...]] = field(default_factory=dict)  # net -> (first, last) row of each row-wrap arrow on this page


def _wraps(refs: tuple[Ref, ...], page: int) -> dict[str, tuple[tuple[int, int], ...]]:
    """The rows each row-wrap arrow of this page spans, by net, from the cut's arrows (layout-0511)."""
    out: dict[str, list[tuple[int, int]]] = {}
    for r in refs:
        if kind_of(r) is RefKind.ARROW and (a := r.ends[0]).page == (b := r.ends[1]).page == page:
            if a.row is None or b.row is None:
                msg = f"arrow {r.net} has an end with no row: the cut sets the row of every arrow end"
                raise CoreError(msg)
            if a.row < b.row:
                out.setdefault(r.net, []).append((a.row, b.row))
    return {n: tuple(v) for n, v in out.items()}


def _split_boxes(hangings: Mapping[tuple[str, str, Orientation], tuple[Hanging, ...]], splits: Container[PinRef]) -> dict[tuple[str, str], Box]:
    """Per split pin (symbol, pin), the box its leg's marker reaches over every orientation (`pin_pitches`)."""
    out: dict[tuple[str, str], Box] = {}
    for (sym, pin, _), hs in hangings.items():
        if PinRef(sym, pin) in splits:
            for h in (h for h in hs if h.kind in {"stub", "tag"}):
                out[sym, pin] = union(out.get((sym, pin), h.box_rel), h.box_rel)
    return out


def _env(plan: PagePlan, cut: CutResult, problem: PlacementProblem, options: Options, shared: _Shared) -> PageEnv:
    """The page's env: its symbols hold the page's hangings, so every stage reads one footprint."""
    attach, stands, splits = shared
    plain = {s.id: s for s in problem.symbols}
    columns = {c.id: c for c in cut.flow.columns}
    blocks = {b.id: b for b in cut.blocks.blocks}
    owners = page_owners(plan, placed_columns(plan, columns, attach, Faces(blocks, plain, options.card_edges[1], options.flip_turn)), blocks)
    refs = cut.spec.reference_plan
    hangings, syms = fold_page(plain, refs, problem, (plan.page, owners, stands, splits), (cut.spec.leads, options))
    page = replace(problem, symbols=tuple(syms[s.id] for s in problem.symbols))
    pcs = placed_columns(plan, columns, attach, Faces(blocks, syms, options.card_edges[1], options.flip_turn))
    fans = {f.id: f for f in cut.flow.fans}
    return PageEnv(
        plan,
        pcs,
        blocks,
        attach,
        syms,
        options,
        cut.flow,
        page,
        columns,
        fans,
        refs,
        pitches={i: lane_step(refs, plan, f, options) for i, f in fans.items()},
        hangings=hangings,
        bare=plain,
        row_tags=cut.row_tags,
        split_boxes=_split_boxes(hangings, splits),
        wraps=_wraps(refs, plan.page),
    )


def page_envs(
    cut: CutResult,
    problem: PlacementProblem,
    options: Options,
    reserves: Mapping[tuple[str, str], int] | None = None,
) -> tuple[PageEnv, ...]:
    """One env per page of the cut, in order; the flow and blocks are the cut's own.

    reserves: a (left column, right column) pair to the tracks its gap holds (stage 7).
    """
    blocks = {b.id: b for b in cut.blocks.blocks}
    stands = cut_stands(problem, cut)  # one cut's facts, the same on every page
    shared = attachments(cut.flow.columns, blocks), stands, cut_splits(stands, cut, problem, options)
    envs = (_env(plan, cut, problem, options, shared) for plan in cut.spec.pages)
    return tuple(replace(env, reserves=reserves or {}) for env in envs)
