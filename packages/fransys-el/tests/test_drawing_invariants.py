"""OVERLAP and OUT_OF_PAGE over finished drawings (DRAWING-INVARIANTS, R323).

Each code has a clean drawing that raises nothing and a drawing with one planted defect.
"""

from dataclasses import replace
from itertools import pairwise
from typing import Any

import fransys as fr
import pytest
import symdef
from _drawn_hand import netlist, swept
from _factory import salted
from _model_build_cover import CABINET_PAGES, cabinet_document
from _reference_pairs import loose_pairs
from conventions_fixtures import house
from fransys.colours import BU
from fransys_el import build_fitted, draw_layout, lay_out_drawn
from fransys_el.drawing_invariants import drawing_invariant_findings, page_overlaps
from fransys_el.drawn_identity import ink_of, inked
from fransys_el.drawn_netlist import drawn_netlist, page_part
from fransys_el.drawn_sweep import drawing_sweep
from ring_cases import bank_model, box_kit
from study_cases import field_case

from electrical_symbols import LIBRARY, drawn_symbol
from fransys_layout.core import Box, CoreError, Size
from fransys_layout.drawing import Drawing, DrawnSymbol, DrawnText, DrawnWire
from fransys_layout.symbols import label_sizes, line_pitch
from fransys_model.derive import port_power_kind, terminals
from fransys_model.kernel import Id, Severity
from fransys_model.layout import Page, layout_of

PAGE = Id(kind="page", value="page-1")


def _portless_part(drawing: Drawing):
    """A page part of planted symbols ("k-a" is no library key): they have no ports. A real build never runs under this."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("fransys_el.drawn_netlist.port_points", lambda *_a, **_k: ())
        return page_part(drawing, {}, LIBRARY)


def _symbol(sid: str, box: Box) -> DrawnSymbol:
    return DrawnSymbol(sid, "k-" + sid, box.x, box.y, "R0", outline=box)


def _drawing(*symbols: DrawnSymbol, texts: tuple[DrawnText, ...] = ()) -> dict[Id[Any], Drawing]:
    return {PAGE: Drawing(Size(100, 100), symbols, (), texts, (), "v")}


def _findings(drawings) -> tuple[Any, ...]:
    """The page invariants over drawings with no ports: a Netlist built from their geometry."""
    return swept(drawing_invariant_findings, netlist({page: _portless_part(drawing) for page, drawing in drawings.items()}))


def _codes(drawings) -> list[str]:
    return [f.code for f in _findings(drawings)]


def test_a_clean_page_raises_nothing():
    clean = _drawing(_symbol("a", Box(1, 1, 10, 10)), _symbol("b", Box(11, 1, 10, 10)))
    assert _codes(clean) == []


def test_two_bodies_with_shared_area_raise_overlap_naming_both_keys():
    planted = _drawing(_symbol("a", Box(1, 1, 10, 10)), _symbol("b", Box(5, 5, 10, 10)))
    (found,) = _findings(planted)
    assert found.code == "OVERLAP"
    assert found.severity is Severity.WARNING
    assert "k-a / k-b" in found.message


def test_a_text_on_a_body_raises_overlap():
    text = DrawnText("T1", Box(2, 2, 4, 2), "designation", "NW")
    planted = _drawing(_symbol("a", Box(1, 1, 10, 10)), texts=(text,))
    assert _codes(planted) == ["OVERLAP"]


def test_a_slot_text_on_a_neighbours_body_or_beyond_the_page_is_seen():
    """TEXT-BOX-MEASURED: the box symdef measured around a slot string is ink the page checks read."""
    owner = replace(_symbol("a", Box(1, 1, 10, 10)), slots=(("marking.x", "X"),), slot_ink=(("marking.x", Box(20, 20, 6, 2)),))
    clear = _drawing(owner, _symbol("b", Box(40, 40, 10, 10)))
    assert _codes(clear) == []
    over = _drawing(owner, _symbol("b", Box(22, 19, 10, 10)))
    assert _codes(over) == ["OVERLAP"]
    out = _drawing(replace(_symbol("a", Box(1, 1, 10, 10)), slots=(("marking.x", "X"),), slot_ink=(("marking.x", Box(97, 20, 6, 2)),)))
    assert _codes(out) == ["OUT_OF_PAGE"]


def test_two_slot_texts_of_one_symbol_that_share_area_raise_text_hides_text_and_two_bodies_stay_overlap():
    """TEXT-BOX-MEASURED, R2667: two pin names of one box that overprint hide each other; names that only touch do not; two bodies are OVERLAP."""
    names = (("marking.a", Box(20, 20, 40, 8)), ("marking.b", Box(36, 20, 40, 8)))
    apart = (("marking.a", Box(20, 20, 16, 8)), ("marking.b", Box(36, 20, 40, 8)))
    assert [
        _codes(_drawing(replace(_symbol("a", Box(1, 1, 10, 10)), slots=tuple((n, "X") for n, _ in ink), slot_ink=ink))) for ink in (names, apart)
    ] == [["TEXT_HIDES_TEXT"], []]
    assert _codes(_drawing(_symbol("a", Box(1, 1, 10, 10)), _symbol("b", Box(5, 5, 10, 10)))) == ["OVERLAP"]


def test_a_body_beyond_the_content_box_raises_out_of_page():
    planted = _drawing(_symbol("a", Box(95, 0, 10, 10)))
    (found,) = _findings(planted)
    assert found.code == "OUT_OF_PAGE"
    assert "k-a" in found.message


def test_a_wire_vertex_on_the_content_edge_raises_out_of_page():
    drawing = Drawing(Size(100, 100), (), (DrawnWire("w", ((0, 10), (50, 10)), "signal"),), (), (), "v")
    assert _codes({PAGE: drawing}) == ["OUT_OF_PAGE"]


@pytest.mark.parametrize("box", [Box(-3, 0, 4, 2), Box(10, 0, 4, 2), Box(10, 98, 4, 2), Box(0, 10, 4, 2), Box(96, 10, 4, 2)])
def test_a_text_beyond_or_touching_the_content_box_edge_raises_out_of_page(box):
    """KI-195 (R746): a box that touches the edge, not only one that crosses it, is out."""
    assert _codes(_drawing(texts=(DrawnText("T1", box, "designation", "NW"),))) == ["OUT_OF_PAGE"]


def _laid(model):
    conventions, kit = house(), box_kit(model)
    kit, _, sets = build_fitted(model, kit, conventions, LIBRARY)
    model, found, drawn, _ = lay_out_drawn(model, kit, sets, conventions, LIBRARY)
    return found, drawn, model, kit


def _laid_bank(count):
    return _laid(bank_model(count))


@pytest.fixture(scope="module")
def wide_box():
    """BOX-ONE-WIDTH: stacked generic boxes whose marks are wider than the pin pitch (KI-1780)."""
    d = fr.design("demo_parts")
    boxes = [d.device(f"G{i}", None, terminals=("BATTERY+", "BATTERY-"), external=True) for i in range(1, 7)]
    for a, b in pairwise(boxes):
        fr.series(a.BATTERY_minus, b.BATTERY_plus, wire=(BU, 0.75))
    return _laid(fr.build(d).model)


@pytest.fixture(scope="module")
def laid():
    return _laid_bank(8)


def test_every_reference_pair_of_the_laid_designs_is_a_conductor(laid, bank40, wide_box):
    """R7398: a tag pair names a wire the model has."""
    assert [loose_pairs(model) for _, _, model, _ in (laid, bank40, wide_box)] == [[], [], []]


@pytest.mark.rule("KEEP-OUT")
def test_keep_out_bank8_overlaps_do_not_rise(laid):
    """Whole class: bank8 has no member of OVERLAP."""
    members = sum(len(page_overlaps(d)[0]) for d in laid[1].values())
    assert members == 0


@pytest.mark.rule("PAGE-FRAME")
def test_page_frame_bank8_has_nothing_outside_the_content_box(laid):
    """Whole class: every body and text of every page lies inside its content box."""
    assert [f for f in laid[0] if f.code == "OUT_OF_PAGE"] == []


def test_an_annex_tag_on_a_body_raises_overlap_and_beyond_the_page_out_of_page():
    """Annex boxes reach the Drawing as TAG texts (R345), so the text checks read them."""
    body = _symbol("a", Box(1, 1, 10, 10))
    on_body = DrawnText("-K1", Box(2, 2, 4, 2), "TAG", "NW")
    off_page = DrawnText("-K1", Box(98, 0, 6, 2), "TAG", "NW")
    assert _codes(_drawing(body, texts=(on_body,))) == ["OVERLAP"]
    assert _codes(_drawing(texts=(off_page,))) == ["OUT_OF_PAGE"]


def test_a_laid_out_model_draws_its_annexes_as_tag_texts_the_checks_read(laid):
    """The annex boxes of the core layout stand in each page's Drawing as TAG texts."""
    _, drawn, *_ = laid
    assert any(t.kind == "TAG" for d in drawn.values() for t in d.texts)


@pytest.fixture(scope="module")
def bank40():
    """The bank-40 build at salt "-", once for the module: two tests read it (WORKING-RULES: a build over 1 s is shared)."""
    return _laid_bank(40)


@pytest.mark.parametrize("salt", ["-", "a", "e"])
def test_a_real_build_passes_its_cut_ends_so_a_page_cut_net_is_not_lost(salt, request):
    """R358 in the real build: a bank cut over pages joins its nets by markers at el's cut ends, at every salt (R1407: lead keeps)."""
    if salt == "-":
        found, drawn, *_ = request.getfixturevalue("bank40")
    else:
        with salted(salt):
            found, drawn, *_ = _laid_bank(40)
    assert len(drawn) > 1
    assert [f for f in found if f.code in {"CONNECTION_NOT_DRAWN", "REFERENCE_UNPLACED"}] == []  # R1506: widen hands every pass's losses to the cut


def test_a_symbol_drawn_at_a_pin_end_over_a_body_raises_overlap_not_anchor_overlap():
    power = DrawnSymbol("pw", "power-24v", 4, 4, "R0", outline=Box(4, 4, 6, 6))
    planted = _drawing(_symbol("a", Box(1, 1, 10, 10)), power)
    (found,) = _findings(planted)
    assert (found.code, "power-24v" in found.message) == ("OVERLAP", True)


MARKER = DrawnSymbol("m", "reference-marker", 10, 12, "R0", outline=Box(10, 10, 6, 4), ports=("P",), net="N")


def _marker_codes(*wires: tuple[Any, ...], dots: tuple[Any, ...] = (), body: bool = False) -> list[str]:
    """The finding codes of a page with the marker above (its port at its origin) and `wires`."""
    symbols = [
        MARKER,
        *(DrawnSymbol("d", "junction-dot", x, y, "R0", outline=Box(x - 1, y - 1, 2, 2)) for x, y in dots),
    ]
    symbols += [_symbol("a", Box(1, 30, 10, 10))] if body else []
    wired = tuple(DrawnWire(f"w{i}", pts, "signal") for i, pts in enumerate(wires))
    drawing = Drawing(Size(100, 100), tuple(symbols), wired, (), (), "v")
    part = replace(_portless_part(drawing), ports={"P": (10, 12)})
    net = netlist({PAGE: part})
    return [f.code for f in swept(drawing_invariant_findings, net)]


@pytest.mark.parametrize(
    ("kind", "box", "found"),
    [
        ("TAG", Box(10, 8, 6, 2), ["TEXT_HIDES_TEXT"]),  # bottom edge on the marker's top edge
        ("TAG", Box(16, 10, 6, 2), ["TEXT_HIDES_TEXT"]),  # left edge on its right edge
        ("TAG", Box(16, 14, 6, 2), []),  # a corner only
        ("TAG", Box(10, 7, 6, 2), []),
        ("WHERE", Box(10, 8, 6, 2), []),
    ],
)
def test_a_tag_sharing_an_edge_with_a_marker_box_raises_text_hides_text(kind, box, found):
    """R7161: the marker's stroke would cover the letters; MARKER's box is (10, 10, 6, 4)."""
    text = DrawnText("-K1", box, kind, "NW")
    assert [c for c in _codes(_drawing(MARKER, texts=(text,))) if c == "TEXT_HIDES_TEXT"] == found


def test_a_wire_ending_inside_a_marker_box_raises_wire_over_marker_alone():
    assert _marker_codes(((1, 11), (12, 11))) == ["WIRE_OVER_REFERENCE"]


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_wire_ending_exactly_on_a_marker_box_edge_raises_wire_over_marker():
    assert _marker_codes(((30, 11), (16, 11))) == ["WIRE_OVER_REFERENCE"]


def test_a_wire_crossing_a_marker_box_or_a_dot_in_it_raises_wire_over_marker():
    assert _marker_codes(((12, 1), (12, 30))) == ["WIRE_OVER_REFERENCE"]
    assert _marker_codes(dots=((13, 11),)) == ["WIRE_OVER_REFERENCE"]


def test_the_wire_that_ends_at_the_markers_own_port_and_a_far_wire_raise_nothing():
    assert _marker_codes(((1, 12), (10, 12)), ((10, 12), (10, 10)), ((40, 1), (40, 50)), dots=((60, 60),)) == []  # R5621: an edge run


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_wire_that_runs_through_its_own_markers_box_before_its_port_raises_wire_over_marker():
    assert _marker_codes(((12, 1), (12, 12), (10, 12))) == ["WIRE_OVER_REFERENCE"]
    assert _marker_codes(((12, 1), (12, 30), (1, 30), (1, 12), (10, 12))) == ["WIRE_OVER_REFERENCE"]
    assert _marker_codes(((1, 12), (10, 12))) == []


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_an_entry_segment_along_the_marker_box_edge_is_exempt_but_one_through_the_interior_is_not():
    assert _marker_codes(((10, 10), (10, 12))) == []  # R2101: ends at the port, runs along the west edge
    assert _marker_codes(((12, 8), (12, 12), (10, 12))) == ["WIRE_OVER_REFERENCE"]
    assert _marker_codes(((6, 11), (10, 11))) == []  # R3571: a lane ends on the flat edge from outside the box
    assert _marker_codes(((14, 11), (10, 11))) == ["WIRE_OVER_REFERENCE"]  # from inside it, it is over the marker


def test_a_wire_from_the_port_straight_through_the_marker_box_raises_wire_over_marker():
    assert _marker_codes(((10, 12), (20, 12))) == _marker_codes(((20, 12), (10, 12))) == ["WIRE_OVER_REFERENCE"]  # R5557


def test_a_wire_through_a_body_that_is_no_marker_is_still_overlap():
    assert _marker_codes(((5, 25), (5, 45)), body=True) == ["OVERLAP"]


def _body_codes(*wires: tuple[Any, ...], key: str = "coil") -> list[str]:
    """The finding codes of a page with a box at (20, 20, 20, 10) of `key` and `wires`."""
    box = Box(20, 20, 20, 10)
    wired = tuple(DrawnWire(f"w{i}", pts, "signal") for i, pts in enumerate(wires))
    drawing = Drawing(Size(100, 100), (DrawnSymbol("h", key, 20, 20, "R0", outline=box),), wired, (), (), "v")
    return _codes({PAGE: drawing})


@pytest.mark.rule("LABEL-LADDER")
@pytest.mark.rule("JOINTS")
@pytest.mark.parametrize(
    "end",
    [pytest.param(30, marks=pytest.mark.rule("WIRE-NEVER-THROUGH-BODY"), id="WIRE-NEVER-THROUGH-BODY"), 60],
)
def test_a_wire_sharing_interior_with_a_body_raises_overlap_ending_inside_or_across(end):
    assert _body_codes(((1, 25), (end, 25))) == ["OVERLAP"]


@pytest.mark.rule("LABEL-LADDER")
def test_a_wire_running_along_a_bodys_edge_raises_overlap_one_per_wire_and_a_corner_touch_is_clear():
    """R1828, layout-0556: an edge run counts as `core.through` says (R1135, R1164); a zero-length corner touch stays clear (R976, R977)."""
    assert _body_codes(((1, 20), (60, 20))) == ["OVERLAP"]
    assert _body_codes(((1, 20), (60, 20)), ((40, 1), (40, 60))) == ["OVERLAP", "OVERLAP"]
    assert _body_codes(((1, 30), (20, 30)), ((40, 30), (60, 30))) == []


@pytest.mark.rule("LABEL-LADDER")
def test_a_diagonal_wire_through_a_body_a_marker_or_a_text_raises_its_finding():
    """R1828: a diagonal segment is the true segment, not a horizontal at its first y."""
    assert _body_codes(((1, 1), (60, 60))) == ["OVERLAP", "WIRE_NOT_ORTHOGONAL"]
    assert _body_codes(((1, 40), (20, 30))) == ["WIRE_NOT_ORTHOGONAL"]  # ends at the corner, no length inside
    assert _marker_codes(((1, 1), (30, 30))) == ["WIRE_OVER_REFERENCE", "WIRE_NOT_ORTHOGONAL"]
    text = DrawnText("T1", Box(20, 20, 20, 10), "designation", "NW")
    drawing = Drawing(Size(100, 100), (), (DrawnWire("w", ((1, 1), (60, 60)), "signal"),), (text,), (), "v")
    assert _codes({PAGE: drawing}) == ["OVERLAP", "WIRE_NOT_ORTHOGONAL"]


@pytest.mark.parametrize(
    "points",
    [((1, 20), (20, 20), (20, 1)), ((60, 20), (40, 20), (40, 1)), ((1, 30), (20, 30), (20, 60)), ((60, 30), (40, 30), (40, 60))],
)
def test_a_wire_bending_on_a_bodys_corner_raises_overlap(points):
    assert _body_codes(points) == ["OVERLAP"]


def test_a_wire_ending_inside_an_ordinary_body_not_at_its_pin_raises_overlap():
    assert _body_codes(((1, 25), (30, 25)), key="k-a") == ["OVERLAP"]


def _dot_page(dot_at: tuple[int, int], pin_at: tuple[int, int]) -> list[str]:
    """OVERLAP members of a terminal body whose pin is at `pin_at` and a dot at `dot_at`."""
    body = DrawnSymbol("t", "terminal", 0, 0, "R0", outline=Box(0, 0, 10, 10), ports=("P",))
    dot = DrawnSymbol("d", "junction-dot", *dot_at, "R0", outline=Box(dot_at[0] - 1, dot_at[1] - 1, 2, 2))
    return page_overlaps(_drawing(body, dot)[PAGE], {"P": pin_at})[0]


@pytest.mark.rule("JOINTS")
@pytest.mark.parametrize(
    "pin",
    [pytest.param((5, 0), id="DOT-OVER-MARKER")],
)
def test_a_dot_on_its_symbols_own_pin_point_is_no_overlap(pin):
    assert _dot_page(pin, pin) == []


def test_a_dot_off_the_pin_point_or_on_another_symbols_pin_still_overlaps():
    assert _dot_page((5, 5), (5, 0)) == ["terminal / junction-dot"]
    assert _dot_page((5, 5), (7, 7)) == ["terminal / junction-dot"]


@pytest.mark.rule("TEXT")
@pytest.mark.parametrize("code", [pytest.param("WHERE_TEXT_FAR", marks=pytest.mark.rule("WHERE-TEXT-PITCH"), id="WHERE-TEXT-PITCH")])
def test_a_where_line_more_than_one_pitch_off_its_stack_raises_where_text_far(code):
    """WHERE-TEXT-PITCH: a where line stands within one `line_pitch` of the line before it, else WHERE_TEXT_FAR; two extents is no longer near."""
    tag = DrawnText("-X1", Box(10, 10, 8, 2), "TAG", "NW", "x")
    pitch = line_pitch(LIBRARY, 2)
    on, off, far = (DrawnText("p2", Box(10, 10 + g, 8, 2), "WHERE", "NW", "x") for g in (pitch, pitch + 1, 2 * pitch + 2))
    assert _codes(_drawing(texts=(tag, on))) == []
    assert _codes(_drawing(texts=(tag, off))) == [code]
    assert _codes(_drawing(texts=(tag, far))) == [code]
    boxed = replace(tag, text="-X1\nwide\nHDR", box=Box(10, 10, 8, 3 * pitch))
    under, inked = (DrawnText("p2", Box(10, 10 + lines * pitch, 8, 2), "WHERE", "NW", "x") for lines in (3, 4))
    assert _codes(_drawing(texts=(boxed, under))) == []
    assert _codes(_drawing(texts=(boxed, inked))) == [code]


def test_a_wire_from_its_own_pin_across_its_own_body_raises_overlap_and_one_leaving_the_pin_outward_is_clear():
    """KI-1283 (R3120): a wire that ends at the body's pin but runs back across the body is a body hit, as layout's route check says."""
    body = DrawnSymbol("t", "k-a", 20, 20, "R0", outline=Box(20, 20, 20, 10), ports=("P",))

    def codes(*points: tuple[int, int]) -> list[str]:
        drawing = Drawing(Size(100, 100), (body,), (DrawnWire("w", points, "signal"),), (), (), "v")
        part = replace(_portless_part(drawing), ports={"P": (30, 20)})
        return [f.code for f in swept(drawing_invariant_findings, netlist({PAGE: part}))]

    assert codes((30, 20), (30, 1)) == []
    assert codes((30, 20), (30, 60)) == ["OVERLAP"]


def _ink(symbol: DrawnSymbol) -> Box:
    """The body symdef measures of the symbol as the writer built it, at its place (render's build, no stretch: a core symbol has none)."""
    made = drawn_symbol(symbol.key, symbol.texts, library=LIBRARY, offsets=dict(symbol.offsets), sides=dict(symbol.sides), turn=symbol.turn)
    built = symdef.repeat(made, symbol.poles, port_format=LIBRARY.port_format) if symbol.poles > 1 else made
    body = symdef.measure(symdef.orient(symdef.leads(built, symbol.leads), symdef.Orientation[symbol.orient]), symdef.Orientation.R0, LIBRARY).body
    return Box(symbol.x + body.min.x, symbol.y + body.min.y, body.width, body.height)


@pytest.mark.parametrize(
    "key",
    [
        "operating-device",
        "lamp",
        "change-over-contact",
        "generic-box",
    ],
)  # terminal is left out: its stamp is the 16 x 16 cell, its ink 4 x 16 (READER-OUTLINE P2 reads the ink, not the stamp)
def test_the_outline_a_core_symbol_carries_is_the_body_symdef_measures_of_it(laid, wide_box, key):
    """READER-OUTLINE W4: the reader's box is ink; a stamp that differs from the measured body is the writer's defect (KI-1366)."""
    drawn = [s for d in (*laid[1].values(), *wide_box[1].values()) for s in d.symbols if s.key == key]
    assert drawn
    assert [s.id for s in drawn if s.outline != _ink(s)] == []


_JUMPER, _ROW = (
    "test_a_loop_back_jumper_on_a_module_leaves_its_chain_standing",
    "test_a_nested_units_relay_row_fed_from_one_breaker_pole_draws_no_shorted_nets",
)


@pytest.mark.parametrize(
    ("case", "with_"), [(_JUMPER, {"jumper": True}), (_ROW, {})], ids=["a wide pin short of the far one", "an idle pin far right"]
)
def test_a_box_over_columns_is_solved_as_wide_as_it_is_drawn(case, with_, monkeypatch):
    """COLUMN-BOX-WIDTH (R7355): the body the layout keeps apart from its neighbours is the drawn one, in the build itself."""
    drawn, place = [], draw_layout.placed_symbols
    monkeypatch.setattr(draw_layout, "placed_symbols", lambda *args: [drawn.append(s) or (p, s) for p, s in place(*args)])
    fr.build(*field_case(case)._design(**with_))
    boxes = [s for s in drawn if s.key == "generic-box"]
    assert boxes
    assert [s.id for s in boxes if s.outline != _ink(s)] == []


def test_a_name_right_of_a_generic_box_stands_4_g_off_its_drawn_edge(wide_box):
    """BOX-ONE-WIDTH: the name is placed from the edge the box is drawn to (KI-1780)."""
    gaps = []
    for d in wide_box[1].values():
        inks = [_ink(s) for s in d.symbols if s.key == "generic-box"]
        for t in d.texts:
            left = [t.box.x - i.x - i.w for i in inks if i.y == t.box.y and i.x < t.box.x]
            gaps += [min(left)] if t.kind == "TAG" and left else []
    assert set(gaps) == {4}


@pytest.mark.parametrize("count", [16, 40])
def test_a_generic_box_is_stamped_as_wide_as_symdef_draws_it_at_every_bank_size(count, request):
    """KI-1366 (R3492): the core packs a box's width from the ends symdef draws, so stamp and ink agree on bank 16 and 40 too."""
    drawn = [
        s for d in (request.getfixturevalue("bank40") if count == 40 else _laid_bank(count))[1].values() for s in d.symbols if s.key == "generic-box"
    ]
    assert drawn
    assert [s.id for s in drawn if s.outline != _ink(s)] == []


def test_the_page_checks_read_the_ink_symdef_measures_not_the_box_the_writer_stamped():
    """READER-OUTLINE: a stamp that hides ink past the page edge or over a neighbour is still reported."""
    lamp = DrawnSymbol("a", "lamp", 0, 50, "R0", outline=Box(0, 50, 2, 2))
    ink = _ink(lamp)
    edge = replace(lamp, x=100 - ink.x - ink.w // 2, outline=Box(40, 50, 2, 2))
    mid = replace(lamp, x=50, outline=Box(10, 10, 2, 2))
    twin = replace(mid, id="b", x=50 + ink.w // 2, outline=Box(80, 80, 2, 2))

    def codes(*symbols: DrawnSymbol) -> list[str]:
        return [f.code for f in swept(drawing_invariant_findings, netlist({PAGE: page_part(inked(_drawing(*symbols)[PAGE], LIBRARY), {}, LIBRARY)}))]

    assert codes(edge) == ["OUT_OF_PAGE"]
    assert codes(mid, twin) == ["OVERLAP"]


def test_a_stretch_along_another_axis_than_x_or_y_is_refused_naming_it():
    """READER-OUTLINE review (b): `ink_of` does not drop a stretch axis it cannot measure."""
    odd = DrawnSymbol("a", "lamp", 0, 0, "R0", outline=Box(0, 0, 2, 2), stretch=(("z", 4),))
    with pytest.raises(CoreError, match="'z'"):
        ink_of(odd, LIBRARY)


def test_the_drawn_netlist_hands_the_checks_the_ink_of_every_symbol(laid):
    """READER-OUTLINE: whatever outline a writer stamps, the netlist's drawings carry the measured one."""
    _, drawn, model, kit = laid
    stamped = {p: replace(d, symbols=tuple(replace(s, outline=Box(0, 0, 1, 1)) if s.outline else s for s in d.symbols)) for p, d in drawn.items()}
    net = drawn_netlist(model, kit, stamped, [], LIBRARY)
    held = [s for part in net.pages.values() for s in part.drawing.symbols if s.outline]
    assert held
    assert all(s.outline == _ink(s) for s in held if s.key in {"lamp", "operating-device", "change-over-contact"})


@pytest.mark.rule("TEXT-HIDES-TEXT")
def test_two_markers_that_meet_are_one_text_hides_text_member_and_a_marker_over_a_plain_body_is_overlap():
    def marker(sid: str, ink: tuple[tuple[str, Box], ...] = ()) -> DrawnSymbol:
        return replace(
            _symbol(sid, Box(1 if sid == "a" else 6, 1, 10, 10)),
            key="reference-marker",
            ports=("P",),
            net="n",
            slots=tuple((n, "X") for n, _ in ink),
            slot_ink=ink,
        )

    slot = (("marking.x", Box(8, 1, 6, 2)),)  # the slot ink of "a" lies on "b": it folds into the pair of the two bodies
    assert _codes(_drawing(marker("a", slot), marker("b"))) == ["TEXT_HIDES_TEXT"]
    assert _codes(_drawing(marker("a"), _symbol("c", Box(6, 1, 10, 10)))) == ["OVERLAP"]


def test_an_overlap_message_names_each_text_string_and_owner_the_wire_id_and_a_position():
    """R1885 (b): the text's string and owner, the wire's id and net, the body's key and place, never the pair kind alone."""
    body = _symbol("a", Box(1, 1, 10, 10))
    text = DrawnText("T1", Box(2, 2, 4, 2), "TAG", "NW", "own-1")
    (on_body,) = page_overlaps(_drawing(body, texts=(text,))[PAGE])[0]
    assert on_body == 'text "T1" (TAG, owner own-1) at (2, 2) / k-a at (1, 1)'
    struck = DrawnText("T2", Box(20, 20, 20, 10), "designation", "NW")
    wire = DrawnWire("w9", ((1, 1), (60, 60)), "signal", net="n-5")
    drawing = Drawing(Size(100, 100), (), (wire,), (struck,), (), "v")
    assert page_overlaps(drawing)[0] == ['wire w9 (net n-5) / text "T2" (designation) at (20, 20)']
    through = Drawing(Size(100, 100), (body,), (replace(wire, points=((1, 5), (30, 5))),), (), (), "v")
    (member,) = (f.message for f in swept(drawing_invariant_findings, netlist({PAGE: _portless_part(through)})))
    assert "wire w9 (net n-5) / k-a at (1, 1)" in member
    owner = replace(_symbol("a", Box(1, 1, 10, 10)), slots=(("marking.x", "PE1"),), slot_ink=(("marking.x", Box(20, 20, 6, 2)),))
    (slot_member,) = page_overlaps(_drawing(owner, _symbol("b", Box(22, 19, 10, 10)))[PAGE])[0]
    assert slot_member == 'text "PE1" (SLOT, owner a) at (20, 20) / k-b at (22, 19)'


@pytest.mark.rule("KEEP-OUT")
def test_a_placed_marker_carries_the_ink_symdef_measures_of_its_text_so_a_wire_across_it_raises_wire_over_marker_alone(bank40):
    """MARKER-OFF-WIRE (R3752): a marker's slot ink is its measured text box; a wire on it is WIRE_OVER_REFERENCE's."""
    _, drawn, *_ = bank40
    markers = [s for d in drawn.values() for s in d.symbols if s.slots and s.net]
    assert markers
    assert all(s.slot_ink and s.slot_ink[0][0] == s.slots[0][0] for s in markers)
    marker = markers[0]
    box = marker.slot_ink[0][1]
    wire = DrawnWire(id="w", points=((box.x - 5, box.y + box.h // 2), (box.x + box.w + 5, box.y + box.h // 2)), style="wire", net="n")
    drawing = Drawing(Size(10_000, 10_000), (marker,), (wire,), (), (), "v")
    assert page_overlaps(drawing)[0] == []
    part = replace(_portless_part(drawing), ports={})
    codes = [f.code for f in swept(drawing_invariant_findings, netlist({PAGE: part}))]
    assert codes == ["WIRE_OVER_REFERENCE"]


@pytest.mark.rule("TEXT-BOX-MEASURED")
def test_a_tags_drawn_box_is_the_block_placement_sized_for_its_lines(tmp_path):
    """Placement reserves `label_sizes` of the tag (`-R1` over `10k`); the TAG box checks read is that block, not one line of the joined string."""
    d = fr.design("demo_parts", location="C1")
    cab = d.location("C1", "Cabinet")
    resistor, relay = d.device("R1", "DEMO-RES-10K"), d.device("K1", "DEMO-RLY-2CO-24")
    fr.series(resistor.resistor[1], relay.coil.A1, wire=(BU, 0.5))
    fr.series(resistor.resistor[2], relay.coil.A2, wire=(BU, 0.5))
    (tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    result = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=tmp_path / "cover.md"))
    tags = [t for drawing in result.drawings.values() for t in drawing.texts if t.kind == "TAG"]
    assert any("\n" in t.text for t in tags)
    for t in tags:
        size = label_sizes(LIBRARY, t.text, house().text_height)
        assert (t.box.w, t.box.h) == ((size.h, size.w) if t.turned else (size.w, size.h)), t.text


def _psu() -> fr.BuildResult:
    """DEMO-PSU-24 with "+" and "-" each wired to a rail terminal: two power symbols on neighbouring pins."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    g = d.device("G1", "DEMO-PSU-24")
    d.ac_supply("MAINS", 230, g.input.L, n=g.input.N)
    d.dc_supply("S", g)
    for tag, rail, pin in (("X1", fr.L_PLUS, "+"), ("X2", fr.M, "-")):
        fr.series(getattr(g.output, pin), d.terminal_strip(tag, "DEMO-TB-2.5", 1, rail=rail)[1].inner, wire=(BU, 0.5))
    return fr.build(d, cabinet_document(cab))


def test_the_demo_psu_draws_its_two_power_symbols_apart():
    assert [f.message for f in _psu().findings if f.code == "OVERLAP"] == []


@pytest.mark.parametrize(("second", "gap", "count"), [("ground", 0, 1), ("power-supply", 0, 0), ("ground", 1, 0)])
def test_power_symbols_of_two_potentials_that_touch_raise_overlap(second, gap, count):
    model = _psu().model
    ports = {port_power_kind(model, t).name: t for t in terminals(model)}
    slot, box = (("marking.supply", "24V"),), Box(0, 0, 8, 8)
    first = DrawnSymbol("a", "power-supply", 0, 0, "R0", outline=box, ports=(ports["SUPPLY"].value,), slots=slot)
    port = ports["SUPPLY" if second == "power-supply" else "GROUND"].value
    other = DrawnSymbol("b", second, 8 + gap, 0, "R0", outline=Box(8 + gap, 0, 8, 8), ports=(port,), slots=slot)
    part = _portless_part(Drawing(Size(100, 100), (first, other), (), (), (), "v"))
    net = netlist({next(iter(layout_of(model, Page))): part}, ids={t.value: t for t in ports.values()})
    assert sum(f.code == "OVERLAP" for f in drawing_sweep(model, net)) == count
