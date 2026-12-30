"""A diagram tab reaches its own cable's line, or the width of its text when no line is there."""

from decimal import Decimal

from fransys_render._cable_pen import Pen
from fransys_render._diagram_boxes import _tab, tab_outer

from electrical_symbols import LIBRARY
from fransys_layout import DiagramBox, DiagramLayout, DiagramLine, DiagramTab, Direction
from fransys_layout.geometry import Point
from fransys_model.kernel import decimal_text, make_id
from fransys_model.vocab import Item

_CABLE = make_id(Item, ("item", "cable"))
_OTHER = make_id(Item, ("item", "other"))
_BOX = make_id(Item, ("item", "box"))
_TAB_PAD = DiagramLayout(diagrams=(), keys=()).tab_pad
_PEN = Pen(LIBRARY, module_mm=Decimal("2.5"), text_height_mm=Decimal("2.5"), pad_g=2, font_g=11, ink="black")


def _mm(g: int) -> str:
    return decimal_text(Decimal(g) * (Decimal("2.5") / Decimal(8)))


def _box(*, x=40, width=24) -> DiagramBox:
    return DiagramBox(box=_BOX, dashed=False, texts=(), x=x, y=8, width=width, height=32, tabs=())


def _line(cable, xs, y) -> DiagramLine:
    return DiagramLine(
        cable=cable,
        a=_BOX,
        b=_BOX,
        label="",
        points=tuple(Point(x=x, y=y) for x in xs),
        text_x=0,
        text_y=0,
    )


def _tab_cell(side, *, line=_CABLE, y=20, text="", text_width=10) -> DiagramTab:
    return DiagramTab(cable=line, side=side, y=y, text=text, text_width=text_width)


def test_a_tab_reaches_the_nearest_point_of_its_own_line_past_the_edge() -> None:
    lines = [_line(_CABLE, [70, 90, 100], 20), _line(_OTHER, [66], 20)]
    assert tab_outer(64, _tab_cell(Direction.E), lines) == 70
    lines = [_line(_CABLE, [30, 10, 0], 20)]
    assert tab_outer(40, _tab_cell(Direction.W), lines) == 30


def test_a_tab_whose_line_has_no_point_at_its_height_has_no_outer_end() -> None:
    assert tab_outer(64, _tab_cell(Direction.E, y=24), [_line(_CABLE, [70], 20)]) is None
    assert tab_outer(64, _tab_cell(Direction.E), [_line(_OTHER, [70], 20)]) is None


def test_a_tab_with_no_line_is_its_text_width_and_two_pads_wide_on_the_outside() -> None:
    reach = 10 + 2 * _TAB_PAD
    east = _tab(_PEN, _box(), _tab_cell(Direction.E), [], _TAB_PAD)
    assert f'x="{_mm(64)}" y="' in east
    assert f'width="{_mm(reach)}"' in east
    assert "<text" not in east
    west = _tab(_PEN, _box(), _tab_cell(Direction.W, text="A1"), [], _TAB_PAD)
    assert f'x="{_mm(40 - reach)}" y="' in west
    assert f'width="{_mm(reach)}"' in west
    assert west.endswith(">A1</text>")
