"""`write_layout` (el-0003): the pages, drawn symbols and drawn wires of a solved core layout.

The planted model solves once for the module, set by set as `lay_out_drawn` does (R6173): its root set holds a
generic box (a sized box with movable pins), so every record family and the box's `lengths` and `offsets` are present.
"""

from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

import pytest
from conventions_fixtures import house
from fransys_el import ProblemError, build_fitted
from fransys_el.codes import FINDING_CODES
from fransys_el.draw_layout import _wires as drawn_wires
from fransys_el.draw_write import write_layout_drawn
from fransys_el.drawn_identity import net_text
from fransys_el.lay_out_core import set_problems
from fransys_el.placement_ids import net_key, symbol_key
from fransys_el.placement_nets import net_ports
from fransys_el.write import write_layout
from fransys_el.write_findings import kernel_findings
from fransys_el.write_ids import symbol_subjects
from fransys_el.write_pages import write_pages
from placement_fixtures import kit_for, planted_model

from electrical_symbols import LIBRARY
from fransys_layout.core import Finding, PinRef, Size, Wire, solve
from fransys_model.derive import drawn_designations, drawn_net_of, net_of, pdf_page, refuses, unit_label
from fransys_model.kernel import Origin, Severity, evolve, make_id
from fransys_model.layout import (
    DrawingSet,
    LinkMarker,
    Membership,
    Page,
    PageRole,
    layout_of,
)
from fransys_model.vocab import NetClass, Node, terminals
lazy from fransys_layout.drawing import DrawnSymbol

if TYPE_CHECKING:
    from fransys_layout.core import CoreLayout
    from fransys_layout.core.values import FindingCode
    from fransys_model.kernel import Model


class Written:
    """The planted model, its kit, drawing set `number`'s solved layout, and what `write_layout` made of them.

    Set 1 is the root's at C1 (S4), set 2 the root set (the generic box), set 3 U1's (its two terminals and their markers).
    """

    def __init__(self, number: int = 2) -> None:
        self.model: Model = planted_model()
        self.kit = kit_for(self.model)
        conventions = house()
        _, (whole, _), _ = build_fitted(self.model, self.kit, conventions, LIBRARY)
        self.sets = tuple(set_problems(self.model, self.kit, whole, (conventions, LIBRARY)))
        scope, cuts, chosen = self.sets[number - 1]
        self.unit, self.problem = scope.of_unit, cuts.problem
        self.layout: CoreLayout = solve(self.problem, chosen)
        self.out, self.findings, self.drawn, _, _ = write_layout_drawn(
            self.model,
            self.unit,
            self.layout,
            self.problem,
            self.kit,
            library=LIBRARY,
        )
        self.pages = {p.number: p for p in layout_of(self.out, Page).values()}
        short = solve(replace(self.problem, area=Size(self.problem.area.w, 80)), chosen)  # rows over a page 80 high
        self.short_findings = short.findings
        self.short_out, self.short_found, self.short_skipped = write_layout(self.model, self.unit, short, self.problem, self.kit, library=LIBRARY)
        self.short_pages = {p.number: p for p in layout_of(self.short_out, Page).values()}


@pytest.fixture(scope="module")
def written() -> Written:
    return Written()


def _symbols(written: Written) -> list[DrawnSymbol]:
    """Every symbol of every page Drawing."""
    return [s for d in written.drawn.values() for s in d.symbols]


def _bodies(written: Written) -> list[DrawnSymbol]:
    """The drawn symbols that stand for a placed function: no junction dot."""
    at = {(p.x, p.y) for pg in written.layout.placement.pages for p in pg.placed}
    return [s for s in _symbols(written) if (s.x, s.y) in at]


def _placed(written: Written) -> dict[tuple[int, int], Any]:
    return {(p.x, p.y): p for pg in written.layout.placement.pages for p in pg.placed}


def test_one_drawing_per_page_and_one_symbol_per_placed_function(written: Written) -> None:
    layout, out = written.layout, written.out
    assert len(layout.pages) == 1  # the root set's one page; U1's two terminals stand on the second set's
    assert len(layout_of(out, Page)) == len(written.drawn) == len(layout.pages)
    assert len(layout_of(out, DrawingSet)) == 1
    assert len(_bodies(written)) == sum(len(p.placed) for p in layout.placement.pages)
    wires = sum(len(d.wires) for d in written.drawn.values())
    assert wires == sum(len(p.wires) for p in layout.routes.pages)


def test_a_symbol_takes_the_key_of_its_pick_and_its_position(written: Written) -> None:
    keys = {symbol_key(written.model, f): pick.key for f, pick in written.kit.items()}
    poles = {symbol_key(written.model, f): pick.poles for f, pick in written.kit.items()}
    placed = {p.sym: p for pg in written.layout.placement.pages for p in pg.placed}
    drawn = sorted((s.key, s.poles, s.x, s.y, s.orient) for s in _bodies(written))
    expected = sorted((keys[sym], poles[sym], p.x, p.y, p.orient.name if hasattr(p.orient, "name") else p.orient) for sym, p in placed.items())
    assert drawn == expected


def test_a_box_carries_its_pin_offsets_and_its_port_rows(written: Written) -> None:
    boxes = [s for s in _bodies(written) if s.key == "generic-box"]
    assert len(boxes) == 1
    box = _placed(written)[boxes[0].x, boxes[0].y]
    assert dict(boxes[0].offsets) == {p.pin: p.x - box.x for p in box.pin_xy}
    assert sorted(name for name, _ in boxes[0].texts) == sorted(dict(boxes[0].offsets))
    assert all(len(row) == 2 for row in boxes[0].texts)


def test_a_symbol_that_is_not_a_box_carries_no_texts_or_offsets(written: Written) -> None:
    plain = [s for s in _bodies(written) if s.key != "generic-box"]
    assert plain
    assert all(not s.texts and not s.offsets for s in plain)


def test_leads_are_the_wired_pins_and_an_unwired_pin_has_none(written: Written) -> None:
    wired = dict(written.layout.wired)
    syms = {s.id: s for s in written.problem.symbols}
    placed = _placed(written)
    drawn = _bodies(written)
    for s in drawn:
        at = placed[s.x, s.y]
        pins = [p.id for p in syms[at.sym].pins]
        assert list(s.leads) == [p for p in pins if (at.page, PinRef(at.sym, p)) in wired]
    assert any(s.leads for s in drawn)
    assert any(len(s.leads) < len(syms[placed[s.x, s.y].sym].pins) for s in drawn)


def test_a_pin_wired_on_another_page_only_has_no_lead_here(written: Written) -> None:
    """R7106: a terminal stands on two pages, and each draws the leads of its own wires; a lead with no wire ends in nothing."""
    far = frozenset(((page + 1, pin), net) for (page, pin), net in written.layout.wired)
    layout = replace(written.layout, wired=far, annotations=replace(written.layout.annotations, markers=()))
    _, _, drawn, _, _ = write_layout_drawn(written.model, written.unit, layout, written.problem, written.kit, library=LIBRARY)
    assert {s.leads for d in drawn.values() for s in d.symbols} == {()}


def test_a_conductor_end_wired_on_another_page_only_has_no_row_here(written: Written) -> None:
    """R7136: the pin's wire is drawn on another page, so no conductor is listed at it here."""
    far = frozenset(((page + 1, pin), net) for (page, pin), net in written.layout.wired)
    layout = replace(written.layout, wired=far, annotations=replace(written.layout.annotations, markers=()))
    out, _, _, _, _ = write_layout_drawn(written.model, written.unit, layout, written.problem, written.kit, library=LIBRARY)
    assert not [m for m in layout_of(out, Membership).values() if m.conductor is not None]


def test_a_page_keeps_its_number_and_its_groups_in_order(written: Written) -> None:
    by_number = {p.number: p for p in layout_of(written.out, Page).values()}
    pages = [by_number[plan.page] for plan in written.layout.pages]
    assert len(by_number) == len(written.layout.pages)
    assert [len(p.groups) for p in pages] == [len(plan.groups) for plan in written.layout.pages]
    assert all([g.index for g in p.groups] == list(range(len(p.groups))) for p in pages)


def test_a_symbol_whose_function_is_not_in_the_kit_is_refused(written: Written) -> None:
    placed = {p.sym for pg in written.layout.placement.pages for p in pg.placed}
    some = next(f for f in written.kit if symbol_key(written.model, f) in placed)
    short = type(written.kit)({f: p for f, p in written.kit.items() if f != some})
    with pytest.raises(ProblemError, match=r"pass the (build's )?kit"):
        write_layout_drawn(
            written.model,
            None,
            written.layout,
            written.problem,
            short,
            library=LIBRARY,
        )


def test_writing_twice_gives_one_model_and_a_refused_set_names_its_skip_once(written: Written) -> None:
    again, _, _ = write_layout(written.model, None, written.layout, written.problem, written.kit, library=LIBRARY)
    assert again == written.out
    assert write_layout_drawn(written.model, None, written.layout, written.problem, written.kit, library=LIBRARY)[4] is False
    assert written.short_skipped
    assert any(refuses((f,)) for f in written.short_found)
    assert all(f.message.count("is not drawn, its drawn-page checks did not run") == refuses((f,)) for f in written.short_found)
    assert [f.code for f in written.short_found].count("DRAWING_SET_REFUSED") == 1


def test_a_core_finding_keeps_its_code_text_and_the_registry_severity(written: Written) -> None:
    net = next(iter(net_ports(written.model)))
    found = kernel_findings(
        written.out,
        [Finding("PAGE_OVERFLOW", "no path", min(written.pages), net), Finding("NO_CELL", "nowhere")],
        {},
        written.pages,
    )
    assert [(f.code, f.message.rpartition(": ")[2]) for f in found] == [
        ("PAGE_OVERFLOW", "no path"),
        ("NO_CELL", "nowhere"),
    ]
    assert found[0].message.startswith("page ")
    assert found[1].message == "nowhere"
    assert [f.severity for f in found] == [Severity.ERROR, Severity.ERROR]
    assert [s.kind for s in found[0].subjects] == ["port"]
    assert found[1].subjects == ()
    assert all(f.fix for f in found)


def test_a_subject_that_is_no_record_names_no_subject(written: Written) -> None:
    (found,) = kernel_findings(written.model, [Finding("NO_BLOCK", "no block", None, "col:9")], {}, {})
    assert found.subjects == ()


def test_an_unmapped_token_beside_a_mapped_one_stays_in_the_message(written: Written) -> None:
    net = next(iter(net_ports(written.model)))
    (found,) = kernel_findings(written.model, [Finding("NO_BLOCK", "no block", None, f"{net},col:9")], {}, {})
    assert [s.kind for s in found.subjects] == ["port"]
    assert found.message == "no block (subject not a model record: col:9)"


def test_a_core_symbol_id_maps_to_its_record(written: Written) -> None:
    """A core symbol id maps to the function it draws, so a fix naming `<subject>` gets one.

    Open gap: CARD_OVERFULL and NO_BLOCK pass a box (blocks_card.py:125, blocks_check.py:24), and
    WIRE_MEETS_NODE names no subject since R3951 item 6. Covered by SPEC-022 (finding subject
    """
    from typing import get_args

    from fransys_layout import FINDING_CODES as LAYOUT_CODES
    from fransys_layout.core.values import FindingCode

    emitted = set(get_args(FindingCode))
    wants = sorted(info.code for info in (*LAYOUT_CODES, *FINDING_CODES) if info.code in emitted and "<subject>" in info.fix)
    assert {"LABEL_NO_ROOM", "LANE_WIRE_DROPPED"} <= set(wants)
    symbols = symbol_subjects(written.model, written.kit)
    sym = next(iter(symbols))
    net = next(iter(net_ports(written.model)))
    for code in wants:
        subject = net if code == "WIRE_MEETS_NODE" else sym
        core = Finding(cast("FindingCode", code), "text", None, subject)
        (found,) = kernel_findings(written.model, [core], symbols, {})
        assert [s.kind for s in found.subjects] in (["function"], ["port"]), code


def test_a_page_overflow_names_the_set_the_page_and_the_designations_of_its_row(written: Written) -> None:
    found = kernel_findings(written.short_out, written.short_findings, symbol_subjects(written.model, written.kit), written.short_pages)
    (first, *_) = (f for f in found if f.code == "PAGE_OVERFLOW")
    assert (first.severity, first.message.partition(", ")[2][:16]) == (Severity.ERROR, "row 0 (devices -")  # R3559: names the row, not the page
    assert "function:" not in first.message
    assert "the page is over by" in first.message


def test_a_page_drawing_carries_the_measured_rows_of_its_layout(written: Written) -> None:
    rows = [r for d in written.drawn.values() for r in d.rows]
    assert [(r.height, r.width, r.term) for r in rows] == [(m.height, m.width, m.term) for m in written.layout.rows]
    assert rows
    assert all(r.devices and all(drawn_designations(written.model, r.devices)) for r in rows)
    assert all(len(set(r.devices)) == len(r.devices) for r in rows)


def test_a_row_finding_prints_the_page_number_its_pdf_prints(written: Written) -> None:
    """A set drawn after another set's page prints its core page 1 as a later PDF page."""
    earlier = DrawingSet(id=make_id(DrawingSet, ("e",)), key=("e",), location=None, number=0, produced_by="t")
    cover = Page(
        id=make_id(Page, ("e", "1")),
        key=("e", "1"),
        drawing_set=earlier.id,
        number=1,
        role=PageRole.POWER,
        sheet_format=None,
        groups=(),
        produced_by="t",
    )
    model = evolve(written.short_out, put=(earlier, cover), origin=Origin(file="t", line=0, note="t"))
    core_number = next(f.page for f in written.short_findings if f.code == "PAGE_OVERFLOW")  # R3559: the page the ERROR names, any number
    page = next(p for p in layout_of(written.short_out, Page).values() if p.number == core_number)
    assert pdf_page(model, None, page) != core_number
    marker = Finding("REFERENCE_UNPLACED", "tag marker at a/1 of net n: no place on its page; stays unmet", core_number, "a,n")
    found = kernel_findings(model, [*written.short_findings, marker], symbol_subjects(written.model, written.kit), written.short_pages)
    first = next(f for f in found if f.code == "PAGE_OVERFLOW")
    assert first.message.startswith(f"page {pdf_page(model, None, page)}, row 0 (devices ")
    unplaced = next(
        f for f in found if f.code == "REFERENCE_UNPLACED" and "tag marker at a/1" in f.message
    )  # the layout has its own on page 5 (R2629)
    assert unplaced.message.startswith(f"page {pdf_page(model, None, page)}: ")
    with pytest.raises(ProblemError, match=f"on page {core_number}.*no sheet number"):
        kernel_findings(model, [marker], {}, {})


def test_a_row_finding_prints_its_set_row_and_devices_from_its_values(written: Written) -> None:
    """WIDER_THAN_PAGE carries unit, row and devices as values; the sentence names each by its label or designation."""
    symbols = symbol_subjects(written.out, written.kit)
    one, two = list(symbols)[:2]
    unit = next(iter(written.out.tables["unit"]))
    page_no = next(iter(written.pages))
    named = {k: kernel_findings(written.out, [Finding("NO_CELL", k)], symbols, {})[0].message for k in (one, two, unit.value)}
    core = Finding("WIDER_THAN_PAGE", "5 G wider than the page", page_no, None, unit.value, 2, (one, two, one))
    (found,) = kernel_findings(written.out, [core], symbols, written.pages)
    sheet = pdf_page(written.out, None, written.pages[page_no])
    assert found.message == f"set {named[unit.value]}, page {sheet}, row 2 (devices {named[one]}, {named[two]}): 5 G wider than the page"


def test_a_finding_in_an_unknown_unit_raises(written: Written) -> None:
    first = next(iter(written.short_pages))  # the short solve's: the root set fills one page
    with pytest.raises(ProblemError, match="unit nowhere"):
        kernel_findings(written.short_out, [Finding("WIDER_THAN_PAGE", "w", first, None, "nowhere", 0)], {}, written.short_pages)


def test_each_set_solves_its_share_in_its_own_unit(written: Written) -> None:
    """R6173: `restriction` gives each set's problem the set's unit, "" for the root set; the core reads no other."""
    homes = ["" if scope.of_unit is None else scope.of_unit.value for scope, _, _ in written.sets]
    assert [cuts.problem.unit for _, cuts, _ in written.sets] == homes
    assert homes[:2] == ["", ""] != homes[2:]


def test_a_bundle_lane_and_a_single_wire_take_the_normal_pen(written: Written) -> None:
    page = next(iter(layout_of(written.out, Page).values()))
    wires = (
        Wire(next(iter(net_ports(written.model))), page.number, ((0, 0), (8, 0)), "routed"),
        Wire(next(iter(net_ports(written.model))), page.number, ((0, 8), (8, 8)), "trunk", lane=2),
    )
    drawn = [w for _, w in drawn_wires(wires, written.model, {page.number: page}, 1)]
    assert [(w.style, w.lanes) for w in drawn] == [("wire", 1), ("wire", 1)]
    assert drawn[0].id != drawn[1].id


def test_a_wire_takes_the_declared_net_of_the_port_its_net_is_named_for(written: Written) -> None:
    """A drawn wire's `net` is the `net_key` of the net its lead port is on."""
    model = written.model
    lead_of = net_ports(model)
    wires = [w for d in written.drawn.values() for w in d.wires]
    assert wires
    for w in wires:
        net = net_of(model, lead_of[w.net])
        assert net is not None
        assert w.net == net_key(model, net.ports)


def test_a_wire_of_a_piece_a_set_cuts_off_spells_its_net_as_the_arrow_does(written: Written, monkeypatch: pytest.MonkeyPatch) -> None:
    """WIRE-NET-NAME: a piece's lead names its wire in the core, but `DrawnWire.net` is `net_text`, the whole net's spelling the arrow prints."""
    model = written.model
    net = next(n for n in (drawn_net_of(model, p) for p in terminals(model)) if n and len(n.ports) > 1)
    other = next(p for p in net.ports if symbol_key(model, p) != net_key(model, net.ports))
    piece = symbol_key(model, other)
    monkeypatch.setattr("fransys_el.draw_layout.net_ports", lambda m: {**net_ports(m), piece: other})
    page = next(iter(written.pages.values()))
    ((_, wire),) = drawn_wires((Wire(piece, page.number, ((0, 0), (8, 0)), "routed"),), model, {page.number: page}, 1)
    assert piece != net_text(model, other)
    assert wire.net == net_text(model, other)


def test_a_wire_of_a_port_on_two_nets_is_drawn(written: Written) -> None:
    """ONE-NET: a `node=` and a supply may each name one pin's net; the wire is drawn on the one drawn net."""
    port = next(iter(terminals(written.model)))
    nets = tuple(
        Node(
            id=make_id(Node, (name,)),
            key=(name,),
            name=None,
            net_class=NetClass.SIGNAL,
            ports=(port,),
        )
        for name in ("one", "two")
    )
    model = evolve(written.model, put=nets, origin=Origin(file="t", line=0, note="t"))
    page = next(iter(layout_of(written.out, Page).values()))
    wire = Wire(net_text(model, port), page.number, ((0, 0), (8, 0)), "routed")
    ((_, drawn),) = drawn_wires((wire,), model, {page.number: page}, 1)
    assert drawn.net == net_text(model, port)


def test_wire_styles_exist(written: Written) -> None:
    page = next(iter(layout_of(written.out, Page).values()))
    wires = (Wire(next(iter(net_ports(written.model))), page.number, ((0, 0), (8, 0)), "routed"),)
    styles = {w.style for _, w in drawn_wires(wires, written.model, {page.number: page}, 1)}
    assert styles == {"wire"} <= {w.id for w in LIBRARY.wires}


def test_a_page_whose_first_group_holds_a_power_net_is_a_power_page(written: Written) -> None:
    every_port = tuple(terminals(written.model))
    net = Node(
        id=make_id(Node, ("all",)),
        key=("all",),
        name=None,
        net_class=NetClass.POWER,
        ports=every_port,
    )
    model = evolve(written.model, put=(net,), origin=Origin(file="t", line=0, note="t"))
    out, _, _ = write_layout(model, None, written.layout, written.problem, written.kit, library=LIBRARY)
    grouped = [p for p in layout_of(out, Page).values() if p.groups]
    assert grouped
    assert {p.role for p in grouped} == {PageRole.POWER}
    before = {p.role for p in layout_of(written.out, Page).values() if p.groups}
    assert before != {PageRole.POWER}


def test_a_page_with_no_group_is_a_control_page(written: Written) -> None:
    plan = replace(written.layout.pages[0], groups=())
    _, pages = write_pages(written.model, (plan,), {})
    assert pages[plan.page].role is PageRole.CONTROL


def test_the_same_net_in_two_drawing_sets_makes_distinct_wires(written: Written) -> None:
    page = next(iter(layout_of(written.out, Page).values()))
    wires = (Wire(next(iter(net_ports(written.model))), page.number, ((0, 0), (8, 0)), "routed"),)
    first = drawn_wires(wires, written.model, {page.number: page}, 1)
    second = drawn_wires(wires, written.model, {page.number: page}, 2)
    assert first[0][1] != second[0][1]


def test_a_kit_with_no_function_for_the_symbols_is_refused(written: Written) -> None:
    with pytest.raises(ProblemError, match="the kit: has no function"):
        tuple(set_problems(written.model, frozendict(), written.problem, (house(), LIBRARY)))


def test_a_call_without_the_symbol_map_is_a_type_error(written: Written) -> None:
    with pytest.raises(TypeError, match="symbols"):
        cast("Any", kernel_findings)(written.model, [Finding("NO_CELL", "nowhere")])


def test_a_fill_under_min_text_names_the_unit_label_not_its_id(written: Written) -> None:
    """KI-1470: a kept thin page is one INFO note, never a warning."""
    unit = next(iter(written.model.tables["unit"]))
    core = Finding("FILL_UNDER_MIN", f"unit {unit.value}, block b: page filled 5%", min(written.pages), "b")
    (found,) = kernel_findings(written.out, [core], {}, written.pages)
    assert found.severity is Severity.INFO
    assert unit.value not in found.message
    assert found.message.partition(": ")[2].startswith(f"unit {unit_label(written.model, unit)}, block b")


def test_the_drawn_net_text_is_the_net_key_of_its_port_not_the_first_port_value(written: Written) -> None:
    """R1615: `net_text` spells a port's drawn net as `Node.id` does (`net_key`), so power leads and markers name the core's net."""
    model = written.model
    for port in list(terminals(model))[:20]:
        net = drawn_net_of(model, port)
        assert net is not None
        assert net_text(model, port) == net_key(model, net.ports) != net.ports[0].value


def test_a_strip_run_tag_owner_maps_to_its_strip(written: Written) -> None:
    """A LABEL_NO_ROOM whose owner is a strip run tag (KI-1525) names the strip, so its `<subject>` fix has a subject."""
    symbols = symbol_subjects(written.model, written.kit)
    strips = {t: i for t, i in symbols.items() if i.kind == "item"}
    assert strips, "the planted model draws a strip"
    owner = next(iter(strips))
    (found,) = kernel_findings(written.model, [Finding("LABEL_NO_ROOM", "text", None, owner)], symbols, {})
    assert list(found.subjects) == [strips[owner]]


def test_the_markers_a_set_returns_are_the_records_laid_holds(written: Written) -> None:
    _, _, _, markers, _ = write_layout_drawn(written.model, None, written.layout, written.problem, written.kit, library=LIBRARY)
    assert markers == tuple(layout_of(written.out, LinkMarker).values())
