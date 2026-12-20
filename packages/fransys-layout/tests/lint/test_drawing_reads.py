"""Known answers for the pure reads of a Drawing (R218)."""

import ast
from pathlib import Path

import pytest

from fransys_layout import drawing_reads
from fransys_layout.core.values import Box, Size
from fransys_layout.drawing import (
    Drawing,
    DrawnOutline,
    DrawnSymbol,
    DrawnText,
    DrawnWire,
    page_texts,
    struck_texts,
    text_overlaps,
    wire_bends,
    wire_crossings,
    wire_length,
)


def _wire(name, *points):
    return DrawnWire(name, tuple(points), "s")


def _text(x, y, w=10, h=4, text="t"):
    return DrawnText(text, Box(x, y, w, h), "k", "NW")


def test_crossing_counts_one() -> None:
    assert wire_crossings([_wire("a", (0, 5), (10, 5)), _wire("b", (5, 0), (5, 10))]) == 1


def test_crossing_negatives() -> None:
    parallel = [_wire("a", (0, 5), (10, 5)), _wire("b", (0, 6), (10, 6))]
    assert wire_crossings(parallel) == 0
    tee = [_wire("a", (0, 5), (10, 5)), _wire("b", (5, 5), (5, 10))]
    assert wire_crossings(tee) == 0
    same = [_wire("a", (0, 5), (10, 5)), _wire("a", (5, 0), (5, 10))]
    assert wire_crossings(same) == 0
    diagonal = [_wire("a", (0, 5), (10, 5)), _wire("b", (0, 0), (10, 10))]
    assert wire_crossings(diagonal) == 0


def test_bends() -> None:
    assert wire_bends([_wire("a", (0, 0), (10, 0), (10, 10), (20, 10))]) == 2


def test_bends_straight_and_zero_length() -> None:
    assert wire_bends([_wire("a", (0, 0), (5, 0), (5, 0), (10, 0))]) == 0


def test_length() -> None:
    assert wire_length([_wire("a", (0, 0), (10, 0), (10, 5)), _wire("b", (0, 0), (0, 3))]) == 18
    assert wire_length([_wire("a", (4, 4))]) == 0


def test_text_overlaps() -> None:
    assert len(text_overlaps([_text(0, 0), _text(5, 2), _text(100, 100)])) == 1


def test_text_touching_does_not_overlap() -> None:
    assert len(text_overlaps([_text(0, 0), _text(10, 0), _text(0, 4)])) == 0


def test_struck() -> None:
    text = _text(0, 0)
    assert len(struck_texts([_wire("a", (-5, 2), (20, 2))], [text])) == 1
    assert len(struck_texts([_wire("a", (5, -5), (5, 20))], [text])) == 1
    wire = _wire("a", (0, 5), (20, 5))
    beside = _text(5, 0, 5, 10)
    assert struck_texts([wire], [beside]) == [(wire, beside)]
    assert struck_texts([_wire("a", (0, 20), (20, 20))], [beside]) == []


@pytest.mark.parametrize(("a", "b"), [((-5, 0), (20, 0)), ((-5, 4), (20, 4)), ((0, -5), (0, 20)), ((10, -5), (10, 20))])
def test_a_wire_along_a_texts_edge_is_no_strike(a: tuple[int, int], b: tuple[int, int]) -> None:
    assert struck_texts([_wire("a", a, b)], [_text(0, 0)]) == []


def test_a_wire_through_a_texts_interior_strikes_even_one_unit_in() -> None:
    text = _text(0, 0)
    for a, b in [((-5, 1), (20, 1)), ((9, -5), (9, 20)), ((-5, -5), (20, 20))]:
        assert len(struck_texts([_wire("a", a, b)], [text])) == 1


def test_struck_negatives() -> None:
    text = _text(0, 0)
    assert len(struck_texts([_wire("a", (-5, 2), (0, 2))], [text])) == 0
    assert len(struck_texts([_wire("a", (-5, 9), (20, 9))], [text])) == 0
    assert len(struck_texts([_wire("a", (-4, 8), (0, 4))], [text])) == 0  # a diagonal touching one corner only


def test_struck_by_a_diagonal() -> None:
    text = _text(0, 0)
    assert len(struck_texts([_wire("a", (-5, -5), (15, 9))], [text])) == 1  # a diagonal across it


def test_page_texts_ends_with_the_ink_of_each_slot_string() -> None:
    owner = DrawnSymbol("s", "k", 0, 0, "R0", slots=(("marking.a", "A1"),), slot_ink=(("marking.a", Box(3, 3, 6, 2)),))
    drawing = Drawing(Size(100, 100), (owner,), (), (_text(0, 0),), (), "v")
    assert [t.box for t in page_texts(drawing)] == [Box(0, 0, 10, 4), Box(3, 3, 6, 2)]


def test_page_texts_order() -> None:
    free, outlined = _text(0, 0, text="f"), _text(2, 2, text="o")
    drawing = Drawing(
        Size(100, 100),
        (),
        (_wire("a", (0, 0), (1, 0)), _wire("b", (0, 0), (1, 0))),
        (free,),
        (DrawnOutline("o", "k", (), outlined), DrawnOutline("p", "k", (), None)),
        "v",
    )
    assert page_texts(drawing) == (free, outlined)


def test_slot_text_carries_the_slot_string() -> None:
    owner = DrawnSymbol("s", "k", 0, 0, "R0", slots=(("marking.a", "A1"), ("marking.b", "B2")), slot_ink=(("marking.b", Box(3, 3, 6, 2)),))
    drawing = Drawing(Size(100, 100), (owner,), (), (), (), "v")
    assert [(t.text, t.kind, t.owner) for t in page_texts(drawing)] == [("B2", "SLOT", "s")]


def test_drawing_reads_defines_no_protocol_class() -> None:
    """The reads take the drawing's own values, so no class in drawing_reads subclasses Protocol."""
    tree = ast.parse(Path(drawing_reads.__file__).read_text())
    bases = [ast.unparse(b).rsplit(".", 1)[-1] for n in ast.walk(tree) if isinstance(n, ast.ClassDef) for b in n.bases]
    assert "Protocol" not in bases


def test_needless_bends_counts_bends_beyond_what_the_ends_need() -> None:
    needless = drawing_reads.needless_bends
    assert needless([(0, 0), (10, 0), (10, 10)]) == 0
    assert needless([(0, 0), (5, 0), (5, 5), (10, 5)]) == 0
    assert needless([(0, 0), (0, 5), (5, 5), (5, 0)]) == 0
    assert needless([(0, 0), (10, 0), (10, 5), (20, 5), (20, 0), (30, 0)]) == 4
    assert needless([(0, 0), (10, 0)]) == 0
    assert needless([(0, 0), (5, 0), (10, 0)]) == 0


def test_a_text_is_struck_as_the_placers_open_room_says() -> None:
    from fransys_layout.core.clearance import Keep, KeepKind, room

    text = _text(0, 0)
    keep = Keep("", text.box, KeepKind.ANCHOR, "t")
    for a, b in [((-5, y), (20, y)) for y in range(-2, 13)] + [((x, -5), (x, 20)) for x in range(-2, 13)]:
        probe = Box(min(a[0], b[0]), min(a[1], b[1]), abs(b[0] - a[0]), abs(b[1] - a[1]))
        assert bool(struck_texts([_wire("a", a, b)], [text])) == bool(room(probe, [keep], edge="open")), (a, b)
