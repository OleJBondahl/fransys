"""The cut ends of a row and the room they take: the one place that says which end is a cut end (R1338, R1634, R1646).

Every site that sizes, steps out or stands a cut end reads `cut_ends`; `stub_room` and `arrow_room` are the y it holds.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from .band import arrow_box
from .flow_values import block_id
from .geometry import marker_box_at, stub_views, tag_lines_of, tagged
from .ref_kind import kind_of
from .values import RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .flow_values import Fan
    from .values import Options, PagePlan, PinRef, Ref, RefEnd


class CutEnd(NamedTuple):
    """One cut end of a fan on a row: its (pin, kind) key, the end, whether it stands at the right, and the poles whose lanes it ends (R1338)."""

    key: tuple[PinRef | None, str]
    end: RefEnd
    right: bool
    poles: frozenset[int]
    lead: int


def pole_of(fan: Fan, pin: PinRef | None) -> int:
    """The pole of the attachment at `pin`: `Attach.pole`, the one source; a plain fan's one lane is pole 0."""
    near = [a for a in fan.attached if pin and a.pin.sym == pin.sym]
    return next((a.pole for a in near if a.pin == pin), near[0].pole if near else 0) if fan.bundled else 0


def _first_row(fan: Fan, plan: PagePlan) -> int | None:
    """The first row of the page that holds a column or card the fan attaches to: where its cross-document stub stands (CL2b)."""
    cols = {a.column for a in fan.attached}
    cards = {block_id("box", a.pin.sym) for a in fan.attached if a.column is None}
    return next((k for k, row in enumerate(plan.rows) if cols.intersection(row.columns) or cards.intersection(row.blocks)), None)


def named_poles(fan: Fan, pin: PinRef | None, also: Iterable[PinRef]) -> frozenset[int]:
    """The poles a mark names: its pin's and those of its `also` pins (R7214)."""
    return frozenset(pole_of(fan, p) for p in (pin, *also))


def _arrow_ends(ref: Ref, fan: Fan, page: int, row: int) -> list[CutEnd]:
    """The ends of an arrow of `fan` at (page, row): `ends[0]` stands right, `ends[1]` left."""
    return [
        CutEnd((e.pin, str(RefKind.ARROW)), e, i == 0, named_poles(fan, e.pin, e.also), pole_of(fan, e.pin))
        for i, e in enumerate(ref.ends[:2])
        if (e.page, e.row) == (page, row)
    ]


def stub_right(ref: Ref, end: RefEnd) -> bool:
    """A stub stands at its lane's right end; of two stubs of one lane on a page with different far ends, the first takes the left."""
    same = [e for e in ref.ends if e.stand is StandClass.TRUNK_END and e.page == end.page]
    return len(same[1:]) != 1 or end != same[0] or end.far == same[1].far


def _stub_ends(ref: Ref, fan: Fan, page: int) -> list[CutEnd]:
    """The end of a stub standing at the trunk end on `page`: one for every pole it stands for (CL2b, KI-757)."""
    return [
        CutEnd(
            (e.pin, str(RefKind.STUB)),
            e,
            right=fan.bundled or stub_right(ref, e),
            poles=named_poles(fan, e.pin, e.also),
            lead=pole_of(fan, e.pin),
        )
        for e in ref.ends
        if e.stand is StandClass.TRUNK_END and e.page == page
    ]


def cut_ends(refs: Iterable[Ref], plan: PagePlan, fans: Iterable[Fan], row: int) -> tuple[CutEnd, ...]:
    """The cut ends of `fans` on (plan.page, row): an arrow's ends there, and a bundle's stub in the first row of its fan (R1338).

    The one place that says which end is a cut end; every site that sizes, steps out or stands one reads it.
    """
    fans = tuple(fans)
    nets = {n for fan in fans for n in (fan.id, *fan.nets)}
    by_kind: dict[RefKind, list[Ref]] = {}
    for ref in [r for r in refs if r.net in nets]:  # no kind is read and nothing is grouped for another fan's reference
        by_kind.setdefault(kind_of(ref), []).append(ref)
    arrows: dict[str, list[Ref]] = {}
    for ref in by_kind.get(RefKind.ARROW, ()):
        arrows.setdefault(ref.net, []).append(ref)
    out: list[CutEnd] = []
    for fan in fans:
        out += (c for r in arrows.get(fan.id, ()) for c in _arrow_ends(r, fan, plan.page, row))
        if RefKind.STUB in by_kind and _first_row(fan, plan) == row:
            out += (c for r in by_kind.get(RefKind.STUB, ()) if r.net in fan.nets for c in _stub_ends(r, fan, plan.page))
    return tuple(out)


def lane_step(refs: Iterable[Ref], plan: PagePlan, fan: Fan, options: Options) -> int:
    """The y between two lanes of `fan`: two grids where two neighbour lanes each carry one at one end, else one."""
    refs = tuple(refs)
    ends = [c for row in range(len(plan.rows)) for c in cut_ends(refs, plan, (fan,), row)]
    led = {(c.right, c.lead) for c in ends}
    return options.wiring_grid * (2 if any((r, k + 1) in led for r, k in led) else 1)


def arrow_ends(refs: Iterable[Ref], plan: PagePlan, fans: Iterable[Fan], row: int) -> tuple[int, int]:
    """The cut ends (of `fans`) at the left and the right end of a row."""
    ends = cut_ends(refs, plan, fans, row)
    return sum(not c.right for c in ends), sum(c.right for c in ends)


def arrow_poles(fan: Fan, refs: Iterable[Ref], plan: PagePlan, row: int) -> tuple[frozenset[int], frozenset[int]]:
    """The poles whose lane ends at a cut end at the (left, right) end of the fan's trunk in the row."""
    ends = cut_ends(refs, plan, (fan,), row)
    return (frozenset(p for c in ends if not c.right for p in c.poles), frozenset(p for c in ends if c.right for p in c.poles))


def arrow_leads(fan: Fan, refs: Iterable[Ref], plan: PagePlan, row: int) -> tuple[frozenset[int], frozenset[int]]:
    """The poles whose lane carries the cut end's marker at the (left, right) end: the one whose end the other lanes of its bundle meet at."""
    ends = cut_ends(refs, plan, (fan,), row)
    return (frozenset(c.lead for c in ends if not c.right), frozenset(c.lead for c in ends if c.right))


def stub_room(refs: Iterable[Ref], plan: PagePlan, fans: Iterable[Fan], r: int, options: Options) -> int:
    """The y the stub boxes at row r's trunk ends take: the tallest, from the `stub_views` the legs' x reads (R1634).

    A stub's box is as tall at either end of the trunk, so both ends count.
    """
    refs = tuple(refs)
    ends = [c.end for c in cut_ends(refs, plan, fans, r) if c.key[1] == str(RefKind.STUB)]
    turned = options.marker_facing[options.arrow_sides[0]]
    heights = [views[turned].h for e in ends if e.pin and (views := stub_views(options.stub_lines, options.stub_table, e.pin, e.also, e.far))]
    return max(heights, default=0)


def arrow_room(refs: Iterable[Ref], plan: PagePlan, fans: Iterable[Fan], tag_fans: Iterable[Fan], at: tuple[int, Options]) -> int:
    """The y a marker takes under row r's trunk line: an arrow's half box, a tag's box, each and one grid (N2, R1646); 0 with none.

    A tag counts where it stands at a pin of `tag_fans` (R3657, R4808): a trunk passes its own fan, the cut's row all (CUT-CND, R1802).
    The one value of the term: the placed trunk, the solved spans and the cut's row size all read it.
    """
    refs = tuple(refs)
    r, options = at
    pins = {a.pin for f in tag_fans for a in f.attached}
    arrow = next(
        (
            arrow_box(options, options.arrow_sides[0], 0, 0, (c.key[0], c.key[1])).h // 2 + options.wiring_grid
            for c in cut_ends(refs, plan, fans, r)
            if c.key[0] is not None and c.key[1] == str(RefKind.ARROW)
        ),
        0,
    )
    tall = options.marker_facing["S"]
    tags = [
        marker_box_at(0, 0, tagged(options, tag_lines_of(options, len(rf.ends)), (e.pin, e.also, e.far)), tall, (e.pin, str(RefKind.TAG))).h
        + options.wiring_grid
        for rf in refs
        if kind_of(rf) is RefKind.TAG and any(e.pin in pins for e in rf.ends)
        for e in rf.ends
        if (e.page, e.row) == (plan.page, r) and e.pin is not None
    ]
    return max([arrow, *tags])
