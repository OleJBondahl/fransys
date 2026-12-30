"""Stage 5, y: stacks, legs at depth, no overlaps, row groups level or dropped."""

from __future__ import annotations

from dataclasses import replace
from itertools import combinations, pairwise
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest
from options_fixtures import core_options
from turn_fixtures import views_of

import fransys_layout.core.place_foreign as foreign
import fransys_layout.core.place_y as home
from fransys_layout.core import Box, Facts, Options, PlacementProblem
from fransys_layout.core.constraints import Graph
from fransys_layout.core.flow_values import Cell
from fransys_layout.core.geometry import (
    cell_anchor,
    cell_footprint,
    overlaps,
    pin_xy,
    shift,
)
from fransys_layout.core.hangings import Hanging
from fransys_layout.core.marker_flags import pair_steps
from fransys_layout.core.node_names import box_y_node, col_node
from fransys_layout.core.pack import PlacedColumn, cell_node
from fransys_layout.core.place_align import Align
from fransys_layout.core.place_trunk import trunk_node
from fransys_layout.core.place_x import place_x
from fransys_layout.core.place_y import grid_up, place_y
from fransys_layout.core.sym_values import Sym
from fransys_layout.core.values import PinRef, Ref, RefEnd, RefKind, Size

from .conftest import MARKERS
from .cut_fixtures import AREA, box_sym, elem
from .flow_builders import conductors, net
from .place_fixtures import bundle_fan, card_with_coils, row_group_three
from .test_place_x import env_of

if TYPE_CHECKING:
    from fransys_layout.core.place_env import PageEnv
    from fransys_layout.core.values import Finding


def solved(prob: PlacementProblem, options: Options | None = None) -> tuple[PageEnv, dict[str, int], tuple[Finding, ...]]:
    """The env, y and findings of the first page of a problem."""
    env = env_of(prob, options)
    x, _ = place_x(env)
    y, findings = place_y(env, x)
    return env, y, findings


def _footprints(env: PageEnv, y: dict[str, int]) -> list[tuple[str, int, int, Box]]:
    """(symbol, lane, index, absolute footprint) of every placed cell of the page."""
    x, _ = place_x(env)
    out = []
    for pc in env.pcs.values():
        for li, cells in enumerate(pc.lanes):
            for i, cell in enumerate(cells):
                sym = env.syms[cell.sym]
                ax, _ = cell_anchor(sym, cell)
                fp = cell_footprint(sym, cell)
                ox = x[col_node(pc.id)] + pc.offsets[li] - ax
                out.append((pc.id, li, i, shift(fp, ox, y[cell_node(pc.id, li, i)])))
    return out


def test_a_bundle_trunks_legs_hang_at_eight_times_lanes_under_it() -> None:
    """Every leg pin lies grid * lanes under the trunk, exactly: legs are equal at that depth."""
    env, y, findings = solved(bundle_fan())
    (fan,) = env.flow.fans
    assert fan.lanes == 3
    assert findings == ()
    for a in fan.legs:
        assert a.column is not None
        pc = env.pcs[a.column]
        cell = pc.lanes[a.lane][a.cell]
        dy = pin_xy(env.syms[cell.sym], cell, a.pin.pin)[1]
        trunk = y[f"trunk:{fan.id}:{pc.row}"]
        assert y[cell_node(pc.id, a.lane, a.cell)] + dy == trunk + env.options.wiring_grid * 3


def test_no_two_footprints_of_one_row_overlap_in_y_and_x() -> None:
    """No two cells overlap, and the cells of one lane keep wire_min between footprints."""
    for prob in (card_with_coils(), row_group_three("X1")):
        env, y, _ = solved(prob)
        feet = _footprints(env, y)
        for (_, _, _, a), (_, _, _, b) in combinations(feet, 2):
            assert not overlaps(a, b)
        lanes = {}
        for col, li, _, fp in feet:
            lanes.setdefault((col, li), []).append(fp)
        for fps in lanes.values():
            assert all(b.y - (a.y + a.h) >= env.options.wire_min for a, b in pairwise(fps))


def _head_ys(env: PageEnv, y: dict[str, int]) -> list[int]:
    return [y[cell_node(pc.id, 0, 0)] for pc in env.pcs.values()]


def test_row_group_members_at_the_same_end_share_one_y() -> None:
    """The three hubs of group X1 stand level; the same hubs outside a group do not."""
    env, y, findings = solved(row_group_three("X1"))
    assert findings == ()
    assert len(set(_head_ys(env, y))) == 1
    env, y, _ = solved(row_group_three(None))
    assert len(set(_head_ys(env, y))) > 1


def _two_heights() -> PlacementProblem:
    """Two coils of different heights hang on one box, both in row group G."""
    coils = [replace(elem("k1", 84, 32), row_group="G"), replace(elem("k2", 84, 48), row_group="G")]
    nets = [net(f"c{i}", f"A1.p{i}", f"k{i}.n") for i in (1, 2)]
    return PlacementProblem(AREA, (box_sym(2), *coils), tuple(nets), facts=Facts(far_ends=conductors(nets)))


def test_two_cells_rigid_to_each_other_at_two_heights_are_asked_no_level() -> None:
    """R6960: both coils hang box_gap under the box, rigid to each other at two heights, so no Align is asked and none dropped."""
    env, y, findings = solved(_two_heights())
    assert findings == ()
    box = env.syms["A1"].body
    for col in ("c:k1", "c:k2"):
        pc = env.pcs[col]
        cell = pc.lanes[0][0]
        dy = pin_xy(env.syms[cell.sym], cell, "n")[1]
        assert y[cell_node(col, 0, 0)] + dy == y[box_y_node("A1")] + box.y + box.h + env.options.box_gap
    assert y[cell_node("c:k1", 0, 0)] != y[cell_node("c:k2", 0, 0)]


def test_place_y_is_deterministic() -> None:
    """Two runs give the same y, in the same key order."""
    for prob in (bundle_fan(), card_with_coils(), row_group_three("X1"), _two_heights()):
        _, y1, f1 = solved(prob)
        _, y2, f2 = solved(prob)
        assert list(y1.items()) == list(y2.items())
        assert f1 == f2


def test_grid_up_rounds_to_the_next_step() -> None:
    assert [grid_up(v, 8) for v in (-9, -8, -1, 0, 1, 8, 9)] == [-8, -8, 0, 0, 8, 8, 16]


@pytest.mark.rule("BOX-GAP-BELOW")
@pytest.mark.parametrize(
    ("foot", "keep", "above", "want"),
    [
        pytest.param(Box(0, -2, 8, 4), None, True, 8, id="body-only"),
        pytest.param(Box(0, -2, 8, 4), Box(0, -22, 8, 22), False, 22, id="keepout-wider"),
        pytest.param(Box(0, -30, 8, 38), None, False, 30, id="footprint-wider-above"),
        pytest.param(Box(0, -4, 8, 40), None, True, 36, id="footprint-wider-below"),
        pytest.param(Box(0, -4, 8, 58), None, True, 54, id="hanging-item"),
        pytest.param(Box(0, -2, 8, 4), None, False, 8, id="flipped-side"),
    ],
)
def test_a_card_box_clears_every_lane_end_by_box_gap_or_the_footprint_or_keepout_reach(monkeypatch, foot, keep, above, want) -> None:
    """BOX-GAP-BELOW: lane 1 runs past lane 0 (a longer stack); the box clears both ends, held to the one that reaches it first."""
    monkeypatch.setattr(home, "_footprint", lambda *_: foot)
    monkeypatch.setattr(home, "view_of", lambda *_: SimpleNamespace(body=Box(0, 0, 0, 0), keepout=keep or Box(0, 0, 0, 0)))
    monkeypatch.setattr(home, "_pin_y", lambda _env, cell, _pin: cell.dy)
    cells = [SimpleNamespace(sym=n, orient="R0", top_pin=None, bottom_pin=None, hold=0, dy=dy) for n, dy in (("A", 0), ("B", 0), ("C", 0))]
    card = SimpleNamespace(body=Box(0, 0, 40, 10), footprint=Box(0, 0, 40, 10))
    syms = {"BOX": card, **{c.sym: None for c in cells}}
    env: Any = SimpleNamespace(
        options=SimpleNamespace(wire_min=4, box_gap=8, wiring_grid=1), syms=syms, attach={"c": ("BOX",)}, flow=SimpleNamespace(fans=(), columns=())
    )
    pc: Any = SimpleNamespace(id="c", lanes=[[cells[0]], [cells[1], cells[2]] if above else [cells[1]]])
    g = Graph()
    home.stack_constraints(g, pc, env, {}, rigid=above)
    home._attach_y(g, pc, env, {}, (above, False))
    y = g.solve() or {}
    ends = [(li, len(lane) - 1 if above else 0) for li, lane in enumerate(pc.lanes)]
    top, bottom = y[box_y_node("BOX")], y[box_y_node("BOX")] + card.footprint.h
    clear = [
        (top - y[cell_node("c", li, i)] - pc.lanes[li][i].dy) if above else (y[cell_node("c", li, i)] + pc.lanes[li][i].dy - bottom) for li, i in ends
    ]
    assert min(clear) == want
    assert clear[1] == want  # the longer lane reaches the box first and holds it


def test_a_foreign_clearance_the_classes_refuse_loosens_the_trunk_that_holds_its_legs_rigid(monkeypatch) -> None:
    """R2294, the four-edge ring: legs hold the trunk 24 above pole 1, the box holds poles 1 and 2 level, the clearance wants 99 above pole 2."""
    trunk, pole1, pole2 = "trunk:f:0", "cell:Q:1", "cell:Q:2"

    def graph(_env, _spans, flags, _rooms):
        g = Graph()
        g.equal(pole1, pole2, 0)
        if trunk in flags[0]:
            g.after(trunk, pole1, 24)
        else:
            g.equal(trunk, pole1, 24)
        return g, None, None

    def clear(g, _env, _x, _spans):
        g.after(trunk, pole2, 99)
        return {pole2}

    for name, value in {
        "_with_spans": lambda env, _x: (env, []),
        "_steps": lambda *_: {},
        "_settle": lambda *_: (frozenset(), ()),
        "_y_graph": graph,
        "clear_foreign": clear,
        "page_aligns": lambda _env, _graph: (),
        "_loosened": lambda *_: (),
    }.items():
        monkeypatch.setattr(home, name, value)
    y, findings = place_y(SimpleNamespace(attach={"Q"}), {})  # ty: ignore[invalid-argument-type] the stages are stubbed, the env is never read
    assert y[pole2] - y[trunk] >= 99
    assert findings == ()


def _lane_sym(sid: str, body: Box, foot: Box) -> Sym:
    return Sym(sid, None, {"": Size(8, 8)}, (), (), views=views_of(body, body, foot, (), ("R0",)), rank=0)


@pytest.mark.parametrize("grown", [16, 90])
def test_a_footprint_over_another_symbols_body_pushes_the_lower_cell_under_it(grown: int) -> None:
    """R4006: a granted room grows a footprint over the next lane's body; the body's cell is ordered under it, none before the grant."""
    small, wide = Box(-8, -8, 16, 16), Box(-8, -8, 76, 16)
    syms = {"S": _lane_sym("S", small, small), "A": _lane_sym("A", wide, wide), "G": _lane_sym("G", small, Box(-8, -8, 16, grown))}
    lanes = ((Cell("S", "R0", None, None), Cell("A", "R0", None, None)), (Cell("G", "R0", None, None),))
    env: Any = SimpleNamespace(syms=syms, options=core_options())
    g = Graph()
    pc = PlacedColumn("c", lanes, (0, 48), 0, flipped=False)
    g.after(cell_node("c", 0, 0), cell_node("c", 0, 1), 16)
    g.after(cell_node("c", 0, 0), cell_node("c", 1, 0), 0)
    home._keep_out(g, pc, env, g.solve() or {}, [])
    solved = g.solve()
    assert solved is not None
    gap = solved[cell_node("c", 0, 1)] - solved[cell_node("c", 1, 0)]
    assert gap >= grown + env.options.wire_min + env.options.box_gap if grown == 90 else gap == 16


@pytest.mark.parametrize("reach", ["body", "footprint"])
def test_a_footprint_over_another_symbols_body_or_footprint_pushes_the_lower_cell_under_it(reach: str) -> None:
    """R4628: the grant reaches the neighbour lane's body or only its footprint (K7): the cell goes under it in each."""
    small, wide = Box(-8, -8, 16, 16), Box(-8, -8, 76, 16)
    a = {"body": _lane_sym("A", wide, wide), "footprint": _lane_sym("A", small, wide)}[reach]
    syms = {"S": _lane_sym("S", small, small), "A": a, "G": _lane_sym("G", small, Box(-8, -8, 16, 90))}
    lanes = ((Cell("S", "R0", None, None), Cell("A", "R0", None, None)), (Cell("G", "R0", None, None),))
    env: Any = SimpleNamespace(syms=syms, options=core_options())
    g, pc = Graph(), PlacedColumn("c", lanes, (0, 48), 0, flipped=False)
    g.after(cell_node("c", 0, 0), cell_node("c", 0, 1), 16)
    g.after(cell_node("c", 0, 0), cell_node("c", 1, 0), 0)
    home._keep_out(g, pc, env, g.solve() or {}, [])
    solved = g.solve()
    assert solved is not None
    assert solved[cell_node("c", 0, 1)] - solved[cell_node("c", 1, 0)] >= 90 + env.options.wire_min + env.options.box_gap


def _keep_out_page(monkeypatch, grown: int, a_body: Box, edges: tuple[tuple[str, str, int], ...]) -> tuple[Any, dict[str, str]]:
    """One column of two lanes (S over A, then G) for place_y, the stages around the y graph stubbed; `edges` are the stacks' order."""
    small, wide = Box(-8, -8, 16, 16), Box(-8, -8, 76, 16)
    syms = {"S": _lane_sym("S", small, small), "A": _lane_sym("A", a_body, wide), "G": _lane_sym("G", small, Box(-8, -8, 16, grown))}
    lanes = ((Cell("S", "R0", None, None), Cell("A", "R0", None, None)), (Cell("G", "R0", None, None),))
    pc = PlacedColumn("c", lanes, (0, 48), 0, flipped=False)
    env: Any = SimpleNamespace(
        syms=syms, options=core_options(), pcs={"c": pc}, plan=SimpleNamespace(rows=[], page=0), flow=SimpleNamespace(fans=[]), attach={}
    )
    nodes = {"S": cell_node("c", 0, 0), "A": cell_node("c", 0, 1), "G": cell_node("c", 1, 0)}
    monkeypatch.setattr(home, "_with_spans", lambda e, _x: (e, []))
    monkeypatch.setattr(home, "_steps", lambda *_: {})
    monkeypatch.setattr(home, "_settle", lambda *_: (frozenset(), frozenset()))
    monkeypatch.setattr(home, "clear_foreign", lambda *_: frozenset())
    monkeypatch.setattr(home, "page_aligns", lambda _env, _graph: [])
    monkeypatch.setattr(home, "_trunked", lambda _env: [])
    monkeypatch.setattr(home, "trunk_levels", lambda *_: frozenset())
    monkeypatch.setattr(home, "_loosened", lambda *_: ())
    monkeypatch.setattr(home, "join_constraints", lambda g, _env: [g.after(nodes[a], nodes[b], d) for a, b, d in edges])
    return env, nodes


@pytest.mark.parametrize("grown", [16, 90])
def test_place_y_keeps_a_granted_footprint_off_the_lower_cells_body(monkeypatch, grown: int) -> None:
    """R4009: place_y itself orders the cell under a footprint a grant grew over its body; with no grant the y stays as the stacks gave it."""
    env, nodes = _keep_out_page(monkeypatch, grown, Box(-8, -8, 76, 16), (("S", "A", 16), ("S", "G", 0)))
    y, findings = place_y(env, {})
    assert findings == ()
    if grown == 90:
        assert y[nodes["A"]] - y[nodes["G"]] >= grown + env.options.wire_min + env.options.box_gap
    else:
        assert (y[nodes["A"]], y[nodes["G"]]) == (16, 0)


def test_the_keep_out_takes_its_side_from_the_stacks_order_not_the_body_y(monkeypatch) -> None:
    """R6387: by body G stands over A, but the stacks put A over G, so the keep-out puts A over G (it raised YCycleError before)."""
    env, nodes = _keep_out_page(monkeypatch, 90, Box(-8, 30, 76, 16), (("S", "A", 0), ("A", "G", 10)))
    y, _ = place_y(env, {})
    assert y[nodes["G"]] - y[nodes["A"]] >= 16 + env.options.wire_min + env.options.box_gap


def test_place_y_raises_when_the_stacks_alone_are_cyclic(monkeypatch) -> None:
    """A page whose stacks, rows and joins alone are cyclic raises before the keep-out runs."""
    env, _ = _keep_out_page(monkeypatch, 16, Box(-8, -8, 76, 16), (("S", "A", 8), ("A", "S", 8), ("S", "G", 0)))
    with pytest.raises(home.YCycleError, match="cyclic y constraints"):
        place_y(env, {})


def test_two_cells_an_alignment_levels_keep_no_order_under_the_keep_out() -> None:
    """KEEP-OUT: aligned members stand side by side, so the footprint-over-body rule gives them no ordering edge (mcc poles)."""
    small, wide = Box(-8, -8, 16, 16), Box(-8, -8, 76, 16)
    syms = {"S": _lane_sym("S", small, small), "A": _lane_sym("A", wide, wide), "G": _lane_sym("G", small, Box(-8, -8, 16, 90))}
    lanes = ((Cell("S", "R0", None, None), Cell("A", "R0", None, None)), (Cell("G", "R0", None, None),))
    env: Any = SimpleNamespace(syms=syms, options=core_options())
    g, pc = Graph(), PlacedColumn("c", lanes, (0, 48), 0, flipped=False)
    g.after(cell_node("c", 0, 0), cell_node("c", 0, 1), 16)
    g.after(cell_node("c", 0, 0), cell_node("c", 1, 0), 0)
    home._keep_out(g, pc, env, g.solve() or {}, [{cell_node("c", 0, 1), cell_node("c", 1, 0)}])
    solved = g.solve()
    assert solved is not None
    assert solved[cell_node("c", 0, 1)] - solved[cell_node("c", 1, 0)] == 16


def test_a_page_whose_stacks_rows_and_joins_alone_are_cyclic_raises_before_the_keep_out(monkeypatch) -> None:
    """The keep-out needs the solved order: a graph with none raises the page's named error, never places without the keep-out."""
    env = env_of(_two_heights())
    env, spans = home._with_spans(env, place_x(env)[0])
    a, b = cell_node("c:k1", 0, 0), cell_node("c:k2", 0, 0)

    def cyclic(g, _env):
        g.after(a, b, 8)
        g.after(b, a, 8)

    monkeypatch.setattr(home, "join_constraints", cyclic)
    with pytest.raises(home.YCycleError, match=r"^cyclic y constraints through symbols .*k1.*k2") as caught:
        home._y_graph(env, spans, (frozenset(), frozenset()), {})
    assert f"ring edges: {a} -> {b} +8; {b} -> {a} +8" in str(caught.value)  # R6387: the edge chain, and no place_foreign guess
    assert "place_foreign" not in str(caught.value)


def _pair_env(*hangs: Hanging) -> Any:
    """A page of one lane, cells A over B (R0), holding `hangs`; a stub names B's top pin, whose mating port is elsewhere."""
    a, b = Cell("A", "R0", "t", "b"), Cell("B", "R0", "t", "b")
    key = {(h.pin.sym, h.pin.pin, "R0"): (h,) for h in hangs}
    refs = (Ref("n1", RefKind.STUB, (RefEnd(1, None, PinRef("B", "t")),), 0),)
    pcs = {"c": SimpleNamespace(id="c", lanes=[[a, b]])}
    return SimpleNamespace(pcs=pcs, hangings=key, refs=refs, plan=SimpleNamespace(page=1), options=core_options(marker_boxes=MARKERS))


def test_a_pair_step_holds_the_measured_box_of_what_hangs_on_its_wire_and_no_reserve_for_a_stub_hung_elsewhere() -> None:
    """R3805: a flag step holds the ink in it; a stub hung at its mating port reserves nothing on the wire it names a pin of."""
    on_wire = Hanging(PinRef("A", "b"), "S", Box(0, 0, 8, 80), "tag")
    beside = Hanging(PinRef("A", "b"), "E", Box(0, 0, 8, 80), "tag")
    assert pair_steps(_pair_env(on_wire)) == {("c", 0, 0): 80}
    assert pair_steps(_pair_env(beside)) == {}


@pytest.mark.rule("BUNDLE-LANE-END")
def test_the_foreign_clearance_reads_the_y_a_level_draws_the_page_at(monkeypatch) -> None:
    """layout-0554, KI-702: a mate level stands a foreign cell on the trunk's line; the clearance sees that y and pushes, as the base y shows none."""
    trunk, cell, pin = trunk_node("f", 0), "cell:F:0:0", "cell:P:0:0"
    g = Graph()
    g.equal(trunk, pin, 0)
    g.at_least(cell, 50)  # the base y: the cell stands 50 under the trunk, clear
    base = g.solve() or {}
    assert base[cell] - base[trunk] == 50
    mate = Align("mate", "P", (((cell, 0), (pin, 0)),))
    monkeypatch.setattr(foreign, "page_aligns", lambda _env, _graph: (mate,))
    monkeypatch.setattr(foreign, "_pushes", lambda _env, _x, y, _span, _held: [(trunk, cell, 10)] if y[cell] - y[trunk] < 10 else [])
    pushed = foreign.clear_foreign(g, SimpleNamespace(), {}, [SimpleNamespace(fan="f", row=0)])  # ty: ignore[invalid-argument-type] stubbed stages never read the env
    assert pushed == {cell}


def test_the_y_graph_runs_the_keep_out_on_each_placed_column_with_the_solved_order(monkeypatch) -> None:
    """KEEP-OUT: `_y_graph` hands every column's lanes the order its own stacks, rows and joins solved."""
    env = env_of(_two_heights())
    env, spans = home._with_spans(env, place_x(env)[0])
    seen: list[tuple[str, dict[str, int]]] = []
    monkeypatch.setattr(home, "_keep_out", lambda _g, pc, _env, y, _levels: seen.append((pc.id, dict(y))))
    home._y_graph(env, spans, (frozenset(), frozenset()), {})
    assert [pc_id for pc_id, _ in seen] == list(env.pcs)
    assert all(y and all(isinstance(v, int) for v in y.values()) for _, y in seen)


@pytest.mark.rule("STRAIGHT")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            test_a_foreign_clearance_the_classes_refuse_loosens_the_trunk_that_holds_its_legs_rigid,
            marks=pytest.mark.rule("ALIGN-RETRY"),
            id="ALIGN-RETRY",
        ),
    ],
)
def test_align_retry(case, monkeypatch) -> None:
    """Class test of ALIGN-RETRY: a refused clearance is solved again with the trunk's legs loose."""
    case(monkeypatch)


@pytest.mark.parametrize(("box", "kind", "grows"), [("X", "", 16), ("Y", "", 0), ("X", "foot", 0), ("X", "trunk", 0)])
def test_the_row_gap_holds_the_room_of_a_box_wire_from_the_row_above(box: str, kind: str, grows: int, monkeypatch) -> None:
    """R7396: only a box wire whose box stands in the row above opens the gap; each footprint stays in its band."""
    monkeypatch.setattr(home, "_footprint", lambda *_: Box(0, 0, 8, 16))
    options = core_options()
    rows = [SimpleNamespace(columns=[c], blocks=[i]) for i, c in enumerate("ab")]
    end = SimpleNamespace(foot=kind == "foot", trunk=kind == "trunk", lane=0, pin=SimpleNamespace(sym=box))
    col = {c: SimpleNamespace(id=c, lanes=[["cell"]], box_pins=[end] if c == "b" else []) for c in "ab"}
    blocks = [SimpleNamespace(anchor=n, holds_box=True) for n in "XY"]
    env: Any = SimpleNamespace(plan=SimpleNamespace(rows=rows), pcs=col, columns=col, blocks=blocks, options=options)

    def solved_ys(rooms: dict[tuple[str, int, int], int]) -> dict[str, int]:
        g = Graph()
        for r in (0, 1):
            home._row_constraints(g, r, env, rooms)
        return g.solve() or {}

    a, b = cell_node("a", 0, 0), cell_node("b", 0, 0)
    before, after = solved_ys({}), solved_ys({("b", 0, -1): options.row_gap + 16})
    assert (after[b] - after[a]) - (before[b] - before[a]) == grows
    assert after[a] + 16 <= after["foot:0"]
    assert after["row:1"] <= after[b]
