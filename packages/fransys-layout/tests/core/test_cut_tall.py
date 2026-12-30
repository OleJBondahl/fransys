"""CUT-TALL: a column more than two pages tall is cut into as many pieces as it needs."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from options_fixtures import core_options

from fransys_layout.core.cut_tall import Tall, _cuts, _fold, _rewrite_block, _wires
from fransys_layout.core.errors import CoreError
from fransys_layout.core.flow_values import Attach, Block, Cell, Column, End, Fan, Lane
from fransys_layout.core.values import PinRef, RefKind

from .conftest import MARKERS
from .cut_fixtures import chain, cut_of, elem, net

if TYPE_CHECKING:
    from fransys_layout.core.flow_values import EndKind

PAGE_H = 822


@pytest.mark.rule("PAGE-CUT")
def test_a_column_of_four_pages_is_cut_into_pieces_that_each_fit_one() -> None:
    """Thirty cells of 96 G stack to 3112 G: no two cuts make the pieces fit, so there are more."""
    ids = [f"k{i:02d}" for i in range(30)]
    result = cut_of([elem(i, 40, 96) for i in ids], chain(ids))
    columns = result.flow.columns
    assert [c.id for c in columns] == [f"c:k00#{chr(97 + k)}" for k in range(len(columns))]
    assert len(columns) >= 4
    assert all(c.height <= PAGE_H for c in columns)
    assert [cell.sym for c in columns for cell in c.lanes[0].cells] == ids
    tags = [r for r in result.spec.reference_plan if r.kind is RefKind.TAG]
    assert len(tags) == len(columns) - 1
    assert not [f for f in result.spec.findings if f.code == "PAGE_OVERFLOW"]


def test_every_piece_of_a_cut_column_has_one_head_and_one_foot_per_lane() -> None:
    """KI-836: one element in parallel with k10 is a member lane shorter than the chain; the cut left it no foot, and the last piece two."""
    ids = [f"k{i:02d}" for i in range(30)]
    nets = [n for n in chain(ids) if n.id not in ("x9", "x10")]
    nets += [net("x9", "k09.s", "k10.n", "m.n"), net("x10", "k10.s", "k11.n", "m.s")]
    result = cut_of([*(elem(i, 40, 96) for i in ids), elem("m", 40, 96)], nets)
    shapes = [(len(c.lanes), len(c.heads), len(c.feet)) for c in result.flow.columns]
    assert len(result.flow.columns) > 2
    assert any(lanes == 2 for lanes, _, _ in shapes)
    assert all(lanes == heads == feet for lanes, heads, feet in shapes)


def test_a_cut_between_cells_with_no_shared_net_is_refused_not_tagged_with_an_empty_net() -> None:
    """F1 row 7: `net_of.get(pin, "")` made a TAG with net "", a reference pair with no conductor; the cut now names the cells."""
    cells = (Cell("a", "R0", "n", "s"), Cell("b", "R0", "n", "s"))
    col = Column("c:a", (Lane(cells, 0),), (End("open"),), (End("open"),), 0, 0)
    joined = net("x", "a.s", "b.n")
    ok = Tall({}, core_options(), 0, 0, dict.fromkeys(joined.pins, "x"), {"x": joined.pins}, {}, {}, (), ())
    assert _wires(col, 0, 1, ok) == (("x", PinRef("a", "s"), PinRef("b", "n")),)
    for net_of in ({}, {PinRef("a", "s"): "x"}, {PinRef("a", "s"): "x", PinRef("b", "n"): "y"}):
        apart = Tall({}, core_options(), 0, 0, net_of, {}, {}, {}, (), ())
        with pytest.raises(CoreError, match="cells a and b of lane 0 in column c:a share no net"):
            _wires(col, 0, 1, apart)


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_width_cut_joined_column_gives_each_parted_joint_a_tag_pair_on_its_net() -> None:
    """KI-1605: seven lanes joined head to head, cut into four pieces; each joint across a cut is a TAG pair on its net, not an open end."""
    ids = [f"k{i}" for i in range(7)]
    lanes = tuple(Lane((Cell(i, "R0", "n", "s"),), 200 * n) for n, i in enumerate(ids))
    heads = (End("open", "h"), *(End("join", "h", PinRef(a, "n")) for a in ids[:-1]))
    col = Column("c", lanes, heads, tuple(End("open", f"f{i}") for i in ids), 32, 1216)
    pins = tuple(PinRef(i, "n") for i in ids)
    env = Tall({i: elem(i) for i in ids}, core_options(marker_boxes=MARKERS), PAGE_H, 500, dict.fromkeys(pins, "h"), {"h": pins}, {}, {}, (), ())
    fold = _fold(col, env)
    assert fold is not None
    assert len(fold.pieces) == 4
    ends = [[(e.column, e.pin) for e in r.ends] for r in fold.joints]
    assert ends == [[(f"c#{chr(97 + k)}", PinRef(f"k{2 * k}", "n")), (f"c#{chr(96 + k)}", PinRef(f"k{2 * k - 1}", "n"))] for k in (1, 2, 3)]
    assert {(r.net, r.kind) for r in fold.joints} == {("h", RefKind.TAG)}


@pytest.mark.rule("REFERENCE-PAIR")
@pytest.mark.parametrize("root", ["open", "fan"])
def test_a_height_cut_joined_column_writes_each_parted_joint_on_its_net(root: EndKind) -> None:
    """R6999: the one-cell branch "m" joins the foot of "k3", a later piece; a TAG pair on net f, under a fan a tap at m's own pin."""
    ids = [f"k{i}" for i in range(4)]
    lanes = (Lane(tuple(Cell(i, "R0", "n", "s") for i in ids), 0), Lane((Cell("m", "R0", "n", "s"),), 200))
    feet = (End(root, "f", PinRef("k3", "s"), fan="F"), End("join", "f", PinRef("k3", "s")))
    col = Column("c", lanes, (End("open"), End("open")), feet, 0, 0)
    nets = [*chain(ids), net("f", "k3.s", "m.s")]
    net_of = {p: n.id for n in nets for p in n.pins}
    syms = {i: elem(i, 40, 96) for i in (*ids, "m")}
    leg = Attach("c", 0, 3, PinRef("k3", "s"), net="f")
    fans = (Fan("F", ("f",), (), (leg,), None, 1, "S"),)
    env = Tall(syms, core_options(marker_boxes=MARKERS), 250, 500, net_of, {n.id: n.pins for n in nets}, {}, {}, fans, ())
    fold = _fold(col, env)
    assert fold is not None
    last = fold.pieces[-1].id
    joints = [(r.net, r.kind, [(e.column, e.pin) for e in r.ends]) for r in fold.joints]
    pair = ("f", RefKind.TAG, [("c#a", PinRef("m", "s")), (last, PinRef("k3", "s"))])
    tap = (leg, Attach("c", 1, 0, PinRef("m", "s"), net="f"))
    assert (joints, list(fold.taps)) == (([pair], []) if root == "open" else ([], [tap]))


@pytest.mark.rule("REFERENCE-PAIR")
@pytest.mark.parametrize(
    ("side", "far", "n", "h", "bounds"),
    [
        (0, "k2.n", 3, 80, ((0, 1, 2, 3), (0, 1, 2, 2))),
        (1, "k2.s", 3, 80, ((0, 1, 2, 3), (0, 1, 2, 2))),
        (1, "k3.s", 4, 64, ((0, 2, 3, 4), (0, 2, 2, 2))),
    ],
    ids=["own-head", "own-foot", "far-foot"],
)
def test_a_height_cut_reserves_tag_room_at_each_lane_end_a_joint_tag_stands_at(
    side: int, far: str, n: int, h: int, bounds: tuple[tuple[int, ...], ...]
) -> None:
    """R7039: lane ("m0", "m1") joins a cell of a later piece; its own end and the far lane end hold the tag as a hop cut's ends do."""
    ids = [f"k{i}" for i in range(n)]
    joined = PinRef(*far.split("."))
    lanes = tuple(Lane(tuple(Cell(i, "R0", "n", "s") for i in cells), 200 * n) for n, cells in enumerate((ids, ("m0", "m1"))))
    ends = [(End("open"), End("open")), (End("open"), End("open"))]
    ends[side] = (End("open", "f", joined), End("join", "f", joined))
    nets = [*chain(ids), *chain(["m0", "m1"], "y")]
    own = PinRef(f"m{side}", "s" if side else "n")
    hop = next((i for i, n in enumerate(nets) if joined in n.pins), None)
    if hop is None:
        nets.append(net("f", far, f"{own.sym}.{own.pin}"))
    else:
        nets[hop] = net("f", *(f"{p.sym}.{p.pin}" for p in (*nets[hop].pins, own)))
    net_of = {p: n.id for n in nets for p in n.pins}
    syms = {i: elem(i, 40, h) for i in (*ids, "m0", "m1")}
    env = Tall(syms, core_options(marker_boxes=MARKERS), 200, 500, net_of, {n.id: n.pins for n in nets}, {}, {}, (), ())
    fold = _fold(Column("c", lanes, ends[0], ends[1], 0, 0), env)
    assert fold is not None
    assert fold.bounds == bounds


def _shared(*ids: str) -> tuple[Tall, tuple[Lane, ...]]:
    """Two lanes of 32 G cells, one letter each, a letter in both lanes one symbol; a page 150 high."""
    net_of = {p: n.id for n in chain(list(ids[0])) + chain(list(ids[1]), "y") for p in n.pins}
    env = Tall({s: elem(s) for s in "".join(ids)}, core_options(marker_boxes=MARKERS), 150, 500, net_of, {}, {}, {"c": 0}, (), ())
    return env, tuple(Lane(tuple(Cell(s, "R0", "n", "s") for s in i), 64 * n) for n, i in enumerate(ids))


def test_a_symbol_two_lanes_share_stands_in_one_piece_and_a_card_keeps_every_piece_of_the_cut() -> None:
    """R6433 (PAGE-CUT): the lane "xd" is cut before x as "abcx" is; a height cut spills no piece of a card."""
    env, lanes = _shared("abcx", "xd")
    pins = (End("boxpin", "h", PinRef("a", "n"), lane=0), End("boxpin", "g", PinRef("x", "n"), lane=1))
    fold = _fold(Column("c", lanes, pins, (End("open"), End("open")), 0, 0), env)
    assert fold is not None
    assert [any(c.sym == "x" for ln in p.lanes for c in ln.cells) for p in fold.pieces] == [False, True]
    card = Block("b", "column", ("c",), "A1", None, None, 0, keep_whole=False, forced_break_before=False, seat="none")
    assert _rewrite_block(card, {"c": fold}, env)[0].columns == ("c#a", "c#b")


def test_two_shared_symbols_in_opposite_order_end_the_cut_as_each_lane_alone_is_cut() -> None:
    env, lanes = _shared("xbcy", "ydex")
    assert _cuts(lanes, env, 80, 0) == [_cuts((ln,), env, 80, 0)[0] for ln in lanes] == [(0, 2, 4)] * 2
