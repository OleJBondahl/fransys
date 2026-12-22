"""`svg`: a hand-built Drawing drawn against symdef called in the plain way (the oracle)."""

import re
from decimal import Decimal
from typing import Any

import pytest
import symdef
from fransys_el import style
from fransys_render.draw import DrawError, svg
from symdef import Weight

from electrical_symbols import LIBRARY, drawn_symbol
from fransys_layout.core.values import Box, Size
from fransys_layout.drawing import (
    Drawing,
    DrawnOutline,
    DrawnSymbol,
    DrawnText,
    DrawnWire,
)

STYLE = style(LIBRARY, muted="grey")
_DASH, _GAP, _DOT, _DOT_GAP = dict(STYLE.dashes)["outline"]
_OUTLINE_DASH = (_DASH, _GAP, _DOT, _DOT_GAP)
M = Decimal(str(STYLE.module_mm))


def drawing(symbols=(), wires=(), **fields: Any) -> Drawing:
    base = {"texts": (), "outlines": ()}
    return Drawing(Size(800, 400), tuple(symbols), tuple(wires), library_version="v", **base | fields)


def oracle(symbol, **kwargs):
    font = LIBRARY.font
    ratio = Decimal(font.cap_height) / Decimal(font.units_per_em)
    dash, gap = dict(STYLE.dashes)["symbol"]
    size = (Decimal(str(STYLE.label_height_mm)) / ratio).quantize(Decimal("0.0001"))
    return symdef.to_fragment_mm(
        symbol,
        module_mm=STYLE.module_mm,
        weights_mm={Weight.NORMAL: STYLE.line_thin_mm, Weight.THICK: STYLE.line_thick_mm},
        dash_mm=(dash, gap),
        dash_dot_mm=_OUTLINE_DASH,
        font_family=STYLE.label_family,
        font_mm=float(size),
        cap_ratio=float(ratio),
        required_slots=LIBRARY.required_slots,
        **kwargs,
    )


def sym(**kw: Any) -> DrawnSymbol:
    base: dict[str, Any] = {"id": "s", "key": "break-contact", "x": 0, "y": 0, "orient": "R0"}
    return DrawnSymbol(**(base | kw))


def test_symbol_with_slots_matches_the_plain_symdef_call():
    drawn = sym(x=80, y=16, slots=(("tag", "-A1"),))
    body = oracle(LIBRARY.get("break-contact"), texts={"tag": "-A1"})
    width, height = format_g(800), format_g(400)
    expected = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="{height}mm"'
        f' viewBox="0 0 {width} {height}">'
        f'<g transform="translate({format_g(80)} {format_g(16)})">{body}</g></svg>'
    )
    assert svg(drawing([drawn]), LIBRARY, STYLE) == expected


def test_deterministic():
    d = drawing([sym(slots=(("tag", "-A1"),))])
    assert svg(d, LIBRARY, STYLE) == svg(d, LIBRARY, STYLE)


def test_translate_coordinates_are_g_to_mm_without_trailing_zeros():
    text = svg(drawing([sym(x=8, y=0)]), LIBRARY, STYLE)
    assert f"translate({format_g(8)} 0)" in text


def format_g(g):
    return f"{(Decimal(g) * M / 8).normalize():f}"


def test_stretched_symbol_matches_symdef_stretch():
    drawn = sym(key="card", stretch=(("x", 320),), leads=("c1", "c2", "c3", "c4"))
    base = symdef.stretch(LIBRARY.get("card"), "x", 40.0)
    assert oracle(base) in svg(drawing([drawn]), LIBRARY, STYLE)


def test_turned_symbol_matches_symdef_orient():
    base = symdef.orient(LIBRARY.get("break-contact"), symdef.Orientation.MR90)
    assert oracle(base) in svg(drawing([sym(orient="MR90")]), LIBRARY, STYLE)


def test_a_table_symbol_is_refused_naming_the_symbol():
    with pytest.raises(DrawError, match=r"symbol 's'.*3 rows.*`texts`"):
        svg(drawing([sym(n=3)]), LIBRARY, STYLE)


def test_no_leads_draws_no_bound_lead():
    base = symdef.leads(symdef.stretch(LIBRARY.get("card"), "x", 40.0), ())
    text = svg(drawing([sym(key="card", stretch=(("x", 320),))]), LIBRARY, STYLE)
    assert oracle(base) in text
    plain = oracle(symdef.stretch(LIBRARY.get("card"), "x", 40.0))
    assert plain not in text


def test_listed_leads_keep_only_their_bound_leads():
    base = symdef.leads(symdef.stretch(LIBRARY.get("card"), "x", 40.0), ("c1", "c3"))
    drawn = sym(key="card", stretch=(("x", 320),), leads=("c1", "c3"))
    assert oracle(base) in svg(drawing([drawn]), LIBRARY, STYLE)


def test_offsets_place_the_ports_along_the_stretch_axis():
    base = symdef.stretch(LIBRARY.get("card"), "x", 40.0, offsets={"c1": 6.0, "c2": 14.0})
    base = symdef.leads(base, ("c1", "c2"))
    drawn = sym(key="card", stretch=(("x", 320),), offsets=(("c1", 48), ("c2", 112)), leads=("c1", "c2"))
    assert oracle(base) in svg(drawing([drawn]), LIBRARY, STYLE)


@pytest.mark.parametrize("stretch", [(), (("x", 320), ("y", 80))])
def test_offsets_need_exactly_one_stretch_axis(stretch):
    drawn = sym(key="card", stretch=stretch, offsets=(("c1", 48),))
    with pytest.raises(DrawError, match=r"symbol 's'.*offsets"):
        svg(drawing([drawn]), LIBRARY, STYLE)


def test_muted_and_tint_reach_the_toolkit():
    base = LIBRARY.get("break-contact")
    expected = oracle(base, tint="red", muted=STYLE.muted_colour)
    assert expected in svg(drawing([sym(muted=True, tint="red")]), LIBRARY, STYLE)


def test_wire_polyline_is_the_symdef_wire_in_absolute_mm():
    points = ((0, 0), (80, 0), (80, 48))
    base = symdef.wire(LIBRARY, "link", [(0.0, 0.0), (10.0, 0.0), (10.0, 6.0)])
    wire = DrawnWire("w", points, "link")
    text = svg(drawing(wires=[wire]), LIBRARY, STYLE)
    assert text.endswith(oracle(base) + "</svg>")
    assert "translate" not in text


def test_two_drawings_differing_in_one_point_differ():
    a = DrawnWire("w", ((0, 0), (80, 0)), "wire")
    b = DrawnWire("w", ((0, 0), (88, 0)), "wire")
    assert svg(drawing(wires=[a]), LIBRARY, STYLE) != svg(drawing(wires=[b]), LIBRARY, STYLE)


def test_a_bundle_draws_one_line_per_lane_at_the_library_pitch():
    one = svg(drawing(wires=[DrawnWire("w7", ((0, 0), (80, 0)), "trunk")]), LIBRARY, STYLE)
    three = svg(drawing(wires=[DrawnWire("w7", ((0, 0), (80, 0)), "trunk", lanes=3)]), LIBRARY, STYLE)
    assert one.count("<polyline") == 1
    assert three.count("<polyline") == 3
    assert 'points="0,2.5 25,2.5"' in three
    assert 'points="0,5 25,5"' in three


def _polylines(text: str) -> list[Any]:
    return re.findall(r"<polyline[^>]*>", text)


def test_three_one_lane_trunk_wires_at_the_pitch_draw_as_one_three_lane_trunk():
    """RL-W1: a bundle is now one wire per conductor, drawn exactly as the lanes were."""
    pitch = int(LIBRARY.grid.wire_pitch)
    lines = [DrawnWire(f"w{k}", ((0, k * pitch), (80, k * pitch)), "trunk") for k in range(3)]
    old = DrawnWire("w", ((0, 0), (80, 0)), "trunk", lanes=3)
    new = svg(drawing(wires=lines), LIBRARY, STYLE)
    assert _polylines(new) == _polylines(svg(drawing(wires=[old]), LIBRARY, STYLE))
    assert len(_polylines(new)) == 3
    g_mm = STYLE.module_mm / LIBRARY.grid.divisions_per_module
    assert pitch * g_mm == 2.5


def test_a_lane_line_off_the_pitch_draws_elsewhere():
    """The can-fail of the test above: the third line one G off the pitch changes the output."""
    pitch = int(LIBRARY.grid.wire_pitch)
    ys = (0, pitch, 2 * pitch + 1)
    lines = [DrawnWire(f"w{k}", ((0, y), (80, y)), "trunk") for k, y in enumerate(ys)]
    old = DrawnWire("w", ((0, 0), (80, 0)), "trunk", lanes=3)
    assert _polylines(svg(drawing(wires=lines), LIBRARY, STYLE)) != _polylines(svg(drawing(wires=[old]), LIBRARY, STYLE))


def test_a_slanted_bundle_is_refused_naming_the_wire():
    wire = DrawnWire("w9", ((0, 0), (80, 24)), "trunk", lanes=2)
    with pytest.raises(DrawError, match=r"w9.*2 lanes.*horizontal or vertical"):
        svg(drawing(wires=[wire]), LIBRARY, STYLE)


def test_an_unknown_wire_style_is_refused_naming_the_wire():
    wire = DrawnWire("w9", ((0, 0), (80, 0)), "no-such-style")
    with pytest.raises(DrawError, match=r"w9.*cannot be drawn"):
        svg(drawing(wires=[wire]), LIBRARY, STYLE)


def _count_texts(text: str) -> int:
    return text.count("<text ")


def test_texts_are_drawn_one_tag_each():
    texts = tuple(DrawnText(f"-A{i}", Box(8 * i, 8, 40, 8), "TAG", "NW") for i in range(3))
    assert _count_texts(svg(drawing(texts=texts), LIBRARY, STYLE)) == 3


def test_a_text_is_symdef_s_corner_text_and_text_tag():
    out = svg(drawing(texts=(DrawnText("-A1", Box(16, 16, 40, 8), "TAG", "SE"),)), LIBRARY, STYLE)
    font = LIBRARY.font
    ratio = font.cap_height / font.units_per_em
    size = round(STYLE.label_height_mm / ratio, 4)
    m, g = STYLE.module_mm, LIBRARY.grid.divisions_per_module
    placed = symdef.corner_text(symdef.Box(symdef.Point(16 / g, 16 / g), symdef.Point(56 / g, 24 / g)), "SE", size / m, font)
    tag = symdef.text_tag(
        "-A1",
        symdef.Point(placed.point.x * m, placed.point.y * m),
        size,
        anchor=placed.anchor,
        font_family=STYLE.label_family,
        turn=placed.turned,
    )
    assert tag in out
    assert 'text-anchor="end"' in tag


def test_an_unknown_corner_is_symdef_s_error_and_not_a_guess():
    anchor: Any = "XX"
    text = DrawnText("-A1", Box(16, 16, 40, 8), "TAG", anchor)
    with pytest.raises(symdef.InvalidValueError, match="corner 'XX' is not valid"):
        svg(drawing(texts=(text,)), LIBRARY, STYLE)


def _placed(body, x_g, y_g):
    x, y = Decimal(x_g) * M / LIBRARY.grid.divisions_per_module, Decimal(y_g) * M / LIBRARY.grid.divisions_per_module
    return symdef.group_mm(body, (float(x), float(y)))


def test_an_outline_is_its_frame_stretched_to_its_points():
    points = ((16, 24), (96, 24), (96, 72), (16, 72), (16, 24))
    frame = LIBRARY.get("unit-outline")
    g = LIBRARY.grid.divisions_per_module
    frame = symdef.stretch(symdef.stretch(frame, "x", 80 / g), "y", 48 / g)
    text = svg(drawing(outlines=(DrawnOutline("o", "unit-outline", points, None),)), LIBRARY, STYLE)
    assert _placed(oracle(frame), 16, 24) in text


def test_an_outline_label_is_drawn_after_the_frame():
    label = DrawnText("-A1", Box(16, 16, 40, 8), "TAG", "NW")
    points = ((16, 24), (96, 72))
    plain = svg(drawing(outlines=(DrawnOutline("o", "group-frame", points, None),)), LIBRARY, STYLE)
    labelled = svg(drawing(outlines=(DrawnOutline("o", "group-frame", points, label),)), LIBRARY, STYLE)
    assert _count_texts(labelled) == _count_texts(plain) + 1


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("outlines", DrawnOutline("o", "nope", ((0, 0), (8, 8)), None), r"outline 'o'.*nope"),
        (
            "outlines",
            DrawnOutline("o", "unit-outline", ((0, 0), (8, 0), (8, 8)), None),
            r"outline 'o'.*rectangle",
        ),
    ],
)
def test_a_bad_outline_or_marker_raises_naming_it(field, value, message):
    with pytest.raises(DrawError, match=message):
        svg(drawing(**{field: (value,)}), LIBRARY, STYLE)


def test_a_box_is_the_symbol_drawn_symbol_builds_at_its_offsets():
    texts = (("1", "1"), ("2", "2"), ("3", "3"))
    drawn = sym(key="generic-box", texts=texts, offsets=(("1", 0), ("2", 16), ("3", 32)))
    base = drawn_symbol("generic-box", texts, library=LIBRARY, offsets={"1": 0, "2": 16, "3": 32})
    text = svg(drawing([drawn]), LIBRARY, STYLE)
    assert oracle(symdef.leads(base, ())) in text


_POLE_LEADS = ("1.in", "1.out", "2.in", "2.out", "3.in", "3.out")


def test_poles_repeat_the_symbol_before_its_leads():
    drawn = sym(key="make-contact", poles=3, leads=_POLE_LEADS)
    base = symdef.leads(symdef.repeat(LIBRARY.get("make-contact"), 3, port_format=LIBRARY.port_format), _POLE_LEADS)
    assert oracle(base) in svg(drawing([drawn]), LIBRARY, STYLE)


def test_a_pole_lead_on_a_single_pole_symbol_is_refused_naming_symbol_and_port():
    with pytest.raises(DrawError, match=r"'s' \('make-contact', 1 poles\).*'1.in'"):
        svg(drawing([sym(key="make-contact", leads=("1.in",))]), LIBRARY, STYLE)


@pytest.mark.rule("G09-PAGE")
@pytest.mark.parametrize(("w", "h", "dx", "dy"), [pytest.param(420, 297, 5, 7, marks=pytest.mark.rule("DRAWING-SVG-TEXT"), id="DRAWING-SVG-TEXT")])
def test_sheet_mm_draws_the_whole_sheet_with_the_drawing_at_the_content_box(w, h, dx, dy):
    """render-0027: the content box offset is a translate, the viewBox the sheet."""
    page = drawing(wires=[DrawnWire("w", ((0, 0), (80, 0)), "wire")])
    plain = svg(page, LIBRARY, STYLE)
    sheet = svg(page, LIBRARY, STYLE, sheet_mm=(w, h, dx, dy))
    body = plain.split(">", 1)[1].removesuffix("</svg>")
    assert f'viewBox="0 0 {w} {h}"' in sheet
    assert f'<g transform="translate({dx} {dy})">{body}</g></svg>' in sheet


def test_draw_error_is_on_the_surface_with_its_docstring():
    import fransys_render

    assert fransys_render.DrawError is DrawError
    assert "DrawError" in fransys_render.__all__
    assert fransys_render.DrawError.__doc__
    assert issubclass(fransys_render.DrawError, ValueError)


# render-0025: `svg` draws a junction-dot `DrawnSymbol` through symdef, no element of its own.
def test_a_junction_dot_symbol_draws_the_librarys_circle_at_its_point() -> None:
    out = svg(drawing([sym(key="junction-dot", x=96, y=88)]), LIBRARY, style(LIBRARY, muted="grey"))
    assert out.count("<circle") == 1
    assert 'class="junction"' not in out
    assert 'transform="translate(' in out


# An outline whose symbol cannot be stretched raises a DrawError naming the outline and its key.
def test_an_outline_key_that_is_not_a_stretchable_frame_raises_naming_it() -> None:
    outline = DrawnOutline("o", "break-contact", ((0, 0), (64, 0), (64, 32), (0, 32)), None)
    with pytest.raises(DrawError, match=r"outline 'o' \('break-contact'\).*use a frame es key"):
        svg(drawing(outlines=(outline,)), LIBRARY, style(LIBRARY, muted="grey"))
