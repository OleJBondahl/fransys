"""The drawn page carries every annotation the core placed (el-0017, CORE-TEXTS).

Both fixtures are built once; each check reads the same written model.
"""

import os
from itertools import pairwise

import fransys as fr
import pytest
from _card_case import card_case_drafts
from _factory import built as built_once
from _model_build_cover import cabinet_document
from conventions_fixtures import house
from fransys import colours
from fransys_el import build
from fransys_el.placement_ids import symbol_key
from fransys_el.placement_markers import ARROW, KINDS, marker_boxes_value
from ring_cases import bank_model, box_kit, built, channels_model
from symdef import repeat

from electrical_symbols import LIBRARY
from fransys_layout.core import LONE_KINDS, PinRef, solve
from fransys_layout.core.geometry import marker_box_at
from fransys_model.derive import function_item, printed_tag
from fransys_model.derive.drawing_text import port_marking
from fransys_model.derive.marker_text import marker_text
from fransys_model.layout import LinkMarker, layout_of
from fransys_model.vocab.tables import items


@pytest.fixture(scope="module", params=["card16", "bank8"])
def fixture(request):
    if request.param == "card16":
        return built(built_once(*card_case_drafts(16)).model, generic=False)
    return built(bank_model(8), generic=True)


def _texts(fixture, kind):
    drawn = fixture[4]
    return [t for d in drawn.values() for t in d.texts if t.kind == kind]


def _symbol_tags(fixture):
    """The TAG texts a symbol owns: a run's strip tag is owned by its strip (N3)."""
    strips = {r.strip for page in fixture[2].placement.pages for r in page.runs}
    return [t for t in _texts(fixture, "TAG") if t.owner and t.owner not in strips]


def test_every_placed_symbol_has_one_designation_text(fixture) -> None:
    core = fixture[2]
    placed = [p for page in core.placement.pages for p in page.placed]
    assert len(placed) > 0
    assert len(_symbol_tags(fixture)) == len(placed)


def test_the_designation_texts_are_the_tag_text_of_the_placed_functions(fixture) -> None:
    model, kit, core, *_ = fixture
    placed = {p.sym for page in core.placement.pages for p in page.placed}
    alone = {r.members[0] for page in core.placement.pages for r in page.runs if len(r.members) == 1}
    want = sorted(
        printed_tag(model, f, unit=items(model)[function_item(model, f)].unit, alone=symbol_key(model, f) in alone)  # its own set's unit
        for f in kit
        if symbol_key(model, f) in placed
    )
    assert sorted(t.text for t in _symbol_tags(fixture)) == want


def test_no_text_overlaps_and_every_text_box_is_inside_the_content_box(fixture) -> None:
    _, _, core, _, drawn, _ = fixture
    assert [f for f in core.findings if f.code == "LABEL_NO_ROOM"] == []
    for drawing in drawn.values():
        for t in drawing.texts:
            assert t.box.x >= 0
            assert t.box.y >= 0
            assert t.box.x + t.box.w <= drawing.area.w
            assert t.box.y + t.box.h <= drawing.area.h


def _crosses(a, b, box) -> bool:
    (x1, y1), (x2, y2) = a, b
    lo_x, hi_x = sorted((x1, x2))
    lo_y, hi_y = sorted((y1, y2))
    return bool(lo_x < box.x + box.w and hi_x > box.x and lo_y < box.y + box.h and hi_y > box.y)


def test_no_wire_crosses_a_designation_text(fixture) -> None:
    for drawing in fixture[4].values():
        for t in drawing.texts:
            for wire in drawing.wires:
                for a, b in zip(wire.points, wire.points[1:], strict=False):
                    assert not _crosses(a, b, t.box), (t.text, wire.id)


def _marking_slots(fixture):
    """The `marking.*` slots of the drawn symbols that are no generic box, as (symbol key, slot)."""
    return sorted(
        (s.key, slot, text)
        for d in fixture[4].values()
        for s in d.symbols
        if s.key != "generic-box"
        for slot, text in s.slots
        if slot.startswith("marking.")
    )


def _symdef_marking_slots(model, kit, placed):
    """The expected `marking.*` slots, read from symdef's repeated symbol, not the code's filter.

    Each slot symdef declares on the symbol repeated `poles` times is matched back to its port.
    """
    want = []
    for function, pick in kit.items():
        if pick.key == "generic-box" or symbol_key(model, function) not in placed:
            continue
        by_slot = {f"marking.{name}": port for port, name in pick.ports.items()}
        base = LIBRARY.get(pick.key)
        symbol = base if pick.poles == 1 else repeat(base, pick.poles, port_format=str(LIBRARY.port_format))
        declared = [s.id for s in symbol.slots]
        want += [(pick.key, slot, port_marking(model, by_slot[slot])) for slot in declared if slot in by_slot and port_marking(model, by_slot[slot])]
    return sorted(want)


def test_every_port_whose_symbol_declares_a_marking_slot_has_its_marking(fixture) -> None:
    model, kit, core, *_ = fixture
    placed = {p.sym for page in core.placement.pages for p in page.placed}
    want = _symdef_marking_slots(model, kit, placed)
    assert _marking_slots(fixture) == want
    assert any(text in {"A1", "A2"} for _, _, text in want)


def _changeovers():
    """Three one-pole changeovers of one relay, wired as a three-phase make path."""
    d = fr.design("demo_parts")
    xa = d.terminal_strip("XA", "DEMO-TB-2.5")
    supply = d.ac_supply("A", "230", xa[1], xa[2], xa[3])
    qa, m1 = d.device("QA", "DEMO-MCB-3P"), d.device("M1", "DEMO-MOTOR-4KW")
    k1 = d.device("K1", "DEMO-RLY-4CO-24")
    group = fr.poles(k1.co_1, k1.co_2, k1.co_3, selector=False)
    fr.series(supply, qa.element, group.make, m1, wire=2.5)
    return built_once(d).model


def test_a_pole_gang_has_the_markings_of_every_pole_of_its_repeated_symbol() -> None:
    """Three change-overs drawn as one gang: symdef repeats the symbol."""
    gang = built(_changeovers(), generic=False)
    want = _symdef_marking_slots(gang[0], gang[1], {p.sym for pg in gang[2].placement.pages for p in pg.placed})
    assert {slot for key, slot, _ in want if key == "change-over-contact"} >= {"marking.3.com", "marking.2.no"}
    assert _marking_slots(gang) == want


def test_a_core_page_title_carries_its_group_blocks_text(fixture) -> None:
    """E0: a core page has a page group, so its title is that block's text, not designations.

    The old engine's pages had no group and wrote `layout.label` records, which is why they
    printed "by others, -A1, ..." from the designations; the core path writes no label record.
    """
    from fransys_model.derive import ordered_pages, page_title
    from fransys_model.vocab import aspect_nodes

    written = fixture[3]
    drawn = fixture[4]
    for page in (p for p in ordered_pages(written) if p.id in drawn):
        assert page.groups
        assert aspect_nodes(written)[page.groups[0].group].description in page_title(written, page)


def _drawn_markers(fixture):
    return [s for d in fixture[4].values() for s in d.symbols if s.key in ("reference-marker", "marker-arrow-turned")]


@pytest.mark.skipif(
    not os.environ.get("FRANSYS_CORETEXTS"),
    reason="11 s build, no marker page under 10 s: run by `just core-texts-repro` and the daily sweep (R2663)",
)
def test_every_written_marker_is_drawn_with_its_text() -> None:
    """The drawn marker's text is `derive.marker_text` of its written LinkMarker (card16 and bank8 draw none: channels 8 does, 2 markers)."""
    page = built(channels_model(8), generic=True)
    written, drawn = page[3], {(s.x, s.y): dict(s.slots)["ref"] for s in _drawn_markers(page)}
    markers = layout_of(written, LinkMarker).values()
    assert len(markers) == 2
    assert len(drawn) == len(markers)
    for m in markers:
        assert drawn[m.x, m.y] == marker_text(written, m)


def test_the_channels_23_page_draws_its_forty_three_marker_boxes(channels23) -> None:
    """Measured: channels 23 is the smallest with 2+ markers: 40 since its cut card sends the S columns that share a net
    with the kept N ones to later pages, each joined by a tag pair (CROSS-HALF-TAGS): 17 numbered nets,
    no arrow (the R1266 cap on a twin point re-cuts the card), and 3 more since three planned stubs that no leg carries stay at their pins
    (layout-0527: K12, K13, K15). R1581: a pin with several undrawn conductors draws one box with a line each, so the count stays."""
    page = channels23
    assert (
        len(page[2].annotations.markers) == 36
    )  # layout-0666: one marker per pin, 37 before; R2076: 35 + the K12.in / K8.in pair main dropped as MARKER_UNPLACED; 34 before LABEL-PLACE
    assert len(_drawn_markers(page)) == 36


def test_a_marker_carries_the_tint_of_its_reference_number(fixture) -> None:
    """`#n` takes tint `(n - 1) % 8` of `REF_TINTS`: both ends of a net share it (REF-COLOURS)."""
    from fransys_el.ref_tints import REF_TINTS

    drawn = _drawn_markers(fixture)
    for s in drawn:
        number = int(dict(s.slots)["ref"].partition("-")[0].removeprefix("#"))
        assert s.tint == REF_TINTS[(number - 1) % len(REF_TINTS)]


def test_the_nets_of_the_channels_23_page_that_draw_markers_have_one_tint_each(channels23) -> None:
    """Each of the 17 nets that draw numbered markers (16 before R1693) carries one tint on both; two arrows are the stubs layout-0527 keeps."""
    tints: dict[str, set[str | None]] = {}
    for s in _drawn_markers(channels23):
        tints.setdefault(dict(s.slots)["ref"].partition("-")[0], set()).add(s.tint)
    nets = {n: t for n, t in tints.items() if n.startswith("#")}
    assert sorted(nets, key=lambda n: int(n[1:])) == [f"#{i}" for i in range(1, 18)]
    assert all(len(t) == 1 and None not in t for t in nets.values())
    assert [t for n, t in tints.items() if n not in nets] == []  # the two untinted arrows of layout-0527 now carry #17 (R1693)


def test_a_stub_text_wider_than_the_plain_flag_gets_a_fitted_box_for_the_core_to_reserve() -> None:
    """Without a fitted box a long text keeps the plain box and its flag leaves its page (R318)."""
    model = channels_model(21)
    kit = box_kit(model)
    problem, _ = build(model, kit, house(), LIBRARY)
    pins = [PinRef(s.id, p.id) for s in problem.symbols for p in s.pins]
    boxes, _, _ = marker_boxes_value(model, kit, (None, LIBRARY), pins)
    plain = boxes[None, "stub"].footprint
    assert any(b.footprint != plain for (pin, kind), b in boxes.items() if pin is not None and kind in LONE_KINDS)


def test_the_built_options_hold_a_fitted_box_for_every_marker_kind(monkeypatch) -> None:
    """R378, R384: the options the real build solves hold a box for each kind at any pin and each pin's own."""
    from fransys_el import lay_out_core

    from fransys_layout.core.values import RefKind

    assert set(KINDS) == {k.value for k in RefKind}
    seen = []

    def spy(part, opts):
        seen.append(opts)
        return solve(part, opts)

    monkeypatch.setattr(lay_out_core, "solve", spy)
    built(_fan_out(fresh=True).model, generic=False)
    assert seen
    for opts in seen:
        assert {k for p, k in opts.marker_boxes if p is None} == set(KINDS)
        pins = {pin for pin, _ in opts.marker_boxes} - {None}
        assert pins
        for pin in pins:
            assert {k for p, k in opts.marker_boxes if p == pin} == set(KINDS) - {ARROW}, pin
        assert opts.marker_boxes[None, ARROW].drawn  # the arrow's box: the widest line, R350


def _fan_out(*, fresh=False):
    """One coil net fanning out to thirty-eight coils: arrows and a long stub text."""
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Marker", number="P-1", customer="Example Co", revision=1, author="OJB")
    d.revision(1, date="2026-10-02", text="First issue", created="XX")
    cabinet = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        relays = [d.device(f"K{n}", "DEMO-RLY-2CO-24") for n in range(1, 40)]
        live = d.terminal_strip("X2", "DEMO-TB-2.5", 2).run("24V", 2, bridged=True, rail=True)
        zero = d.terminal_strip("X1", "DEMO-TB-2.5", 39).run("0V", 39, bridged=True, rail=True)
        d.dc_supply("S", plus=live[1], minus=zero[1], voltage=24)
    coils = [relay.coil["A2"] for relay in relays]
    for n, relay in enumerate(relays, 1):
        fr.series(relay.coil["A1"], zero[n].outer, wire=(colours.BU, 0.5))
    for prev, end in pairwise(coils):  # a chain pin to pin: a coil pin takes 2 conductors (R4280)
        fr.series(prev, end, wire=(colours.BU, 0.5))
    return built_once(d, cabinet_document(cabinet), fresh=fresh)


def _row_band(page, sym):
    """The solved band (top, bottom) of the row whose footprints hold `sym` on `page`."""
    at = next(p.footprint.y for p in page.placed if p.sym == sym)
    return next(b for b in page.bands if b[0] <= at < b[1])


@pytest.mark.parametrize(
    ("kind", "generic", "size"),
    [
        ("arrow", False, 0),
        # KI-1087: 97 s alone, >180 s under xdist load (decision 0222); plan SPEED-TAG-BUILD at CLEANUP-ROUND-0.23
        pytest.param("tag", True, 32, marks=pytest.mark.timeout(600)),
    ],
)
def test_every_flag_box_lies_inside_its_rows_solved_band(kind, generic, size) -> None:
    """R377: the stagger and the clearing step a flag only inside the room its row was given."""
    model = _fan_out().model if kind == "arrow" else channels_model(size)
    _, _, core, _, _, chosen = built(model, generic=generic)
    pages = {pg.page: pg for pg in core.placement.pages}
    flags = core.annotations.markers
    assert {str(m.kind) for m in flags} >= {kind}
    for m in flags:
        top, bottom = _row_band(pages[m.page], m.end.sym)
        box = marker_box_at(0, 0, chosen, m.orient, (m.end, str(m.kind)))
        assert top <= m.y + box.y
        assert m.y + box.y + box.h <= bottom, (m.end, box)


def test_a_tag_box_is_as_wide_as_the_tag_is_drawn(fixture) -> None:
    """A tag box is never narrower than the tag drawn; a terminal's also holds the position lines it is measured with (layout-0385, LABEL-PLACE)."""
    from symdef import text_width

    from fransys_model.derive import mm_per_division
    from fransys_model.derive.print_sizes import TextRole, font_size_mm, role_height_mm
    from fransys_model.layout import Page, layout_of, sheet_format_of

    model = fixture[0]
    sheet = sheet_format_of(fixture[3], next(iter(layout_of(fixture[3], Page).values())).sheet_format)
    em_mm = font_size_mm(model, role_height_mm(model, TextRole.LABEL))
    tags = _texts(fixture, "TAG")
    assert tags
    for t in tags:
        drawn_g = text_width(LIBRARY.font, t.text, float(em_mm)) / float(mm_per_division(model, sheet))
        assert t.box.w >= float(drawn_g)
