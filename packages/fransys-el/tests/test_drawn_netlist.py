"""The drawn netlist is checked against the model (DRAWN-NETLIST, el-0052).

A clean build raises none of the sweep's codes. Each class is planted as a small patch to a
finished drawing: join two nets, move a wire end to a neighbour port, drop a junction dot, unpair a
"""

import importlib
import itertools
import os
import tomllib
from collections import Counter
from dataclasses import replace
from functools import cache
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, NamedTuple, cast

import fransys as fr
import pytest
import test_box_device_contact_stands_in_its_circuit as box_case
import test_same_page_black_box_gets_a_drawn_wire as same_page_case
from _card_case import card_case_drafts
from _drawn_built import Built, built_of, netlist
from _expected_codes import expect_codes
from _factory import built as built_once
from _factory import folded
from _field_designs import fc_unit
from _model_build_cover import unit_document
from conventions_fixtures import house
from fransys._finding_text import described_parts
from fransys._layout_core import lay_out_on_core
from fransys.colours import BK, BU, GNYE
from fransys_el import build, drawn_power, drawn_printed, drawn_references, skipped_findings, symbol_kit
from fransys_el import draw_power as draw_power_module
from fransys_el import drawn_identity as drawn_identity_module
from fransys_el import drawn_netlist as drawn_netlist_module
from fransys_el import drawn_nets as drawn_nets_module
from fransys_el import read_markers as read_markers_module
from fransys_el.drawn_finding import drawn_finding
from fransys_el.drawn_identity import net_text
from fransys_el.drawn_nets import _unmarked
from fransys_el.drawn_places import places_of
from fransys_el.drawn_sweep import drawing_sweep
from fransys_el.placement_ids import net_key
from fransys_el.placement_joins import node_joins
from fransys_el.placement_skips import SPARE_TERMINAL
from gate_scan import check_stock, stock
from placement_fixtures import planted_model, sid
from ring_cases import bank_model, box_kit
from test_a_clean_relay_loop_builds_with_every_net_and_function_drawn import _built as relay_loop_built
from test_drawn_readers import INK_CASES, _ink
from test_drawn_subjects import _built as subjects_built

from electrical_symbols import LIBRARY, MARKER_SLOT
from fransys_layout.core import Box, PinRef
from fransys_layout.core.cut_account_check import account_findings
from fransys_layout.core.outputs import Marker, Refused
from fransys_layout.core.route_env import lost_key
from fransys_layout.core.values import RefKind
from fransys_layout.drawing import DrawnSymbol, DrawnText, DrawnWire
from fransys_model.derive import (
    ConductorEnd,
    PowerKind,
    drawn_net_of,
    drawn_physical_nets,
    far_pins,
    function_item,
    is_bridge,
    item_of_port,
    link_groups,
    net_of,
    page_reference_text,
    port_designation,
    port_power_kind,
    rail_drawn_by,
    reference_targets,
    required_drawn,
    required_groups,
    terminal_items,
)
from fransys_model.kernel import Id, Severity, UnionFind
from fransys_model.layout import LinkMarker, Page, StarKind, layout_of
from fransys_model.vocab.tables import conductors, terminals

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from fransys_layout.drawing import Drawing
    from fransys_model.vocab import Terminal

loop_stage = importlib.import_module("fransys_layout.core.route_loop")

CODES = {
    "CONNECTION_NOT_DRAWN",
    "DRAWING_SHORTS_NODES",
    "CONNECTION_DRAWN_TWICE",
    "WIRE_NOT_ORTHOGONAL",
    "MISSING_JUNCTION_DOT",
    "DANGLING_WIRE_END",
}


def _built(bank: int, monkeypatch: pytest.MonkeyPatch, *, symbols: bool = False) -> Built:
    model = built_once(*card_case_drafts(bank), fresh=True).model if symbols else bank_model(bank)
    return built_of(model, symbol_kit(model, LIBRARY) if symbols else box_kit(model), monkeypatch)


@pytest.fixture(scope="module")
def bank8():
    with pytest.MonkeyPatch.context() as patch:
        return _built(8, patch)


@pytest.fixture(scope="module")
def card16():
    with pytest.MonkeyPatch.context() as patch:
        return _built(16, patch, symbols=True)


@pytest.fixture(scope="module")
def bank40():
    with pytest.MonkeyPatch.context() as patch:
        return _built(40, patch)


def _at(part, point) -> str | None:
    return next((str(p) for p, at in part.ports.items() if at == point), None)


def _wire_between_ports(built: Built):
    """(page, index) of a one-lane wire with a port at each end, found in the build."""
    for page, part in built.netlist().pages.items():
        for i, wire in enumerate(part.drawing.wires):
            ends = (_at(part, wire.points[0]), _at(part, wire.points[-1]))
            if all(ends) and ends[0] != ends[1]:
                return page, i
    pytest.fail("no wire between two ports")


def test_a_clean_build_raises_none_of_the_sweeps_codes(bank8, bank40):
    """The bank of 8 raises no code of the sweep since ROUTING's guard (R439)."""
    assert bank8.codes() & CODES == set()
    assert bank40.codes() & {"CONNECTION_DRAWN_TWICE"} == set()


def test_a_pair_with_an_end_off_the_document_is_not_drawn_whatever_the_core_claims(bank8):
    """R4873, R4454: a port placed on no page leaves both its ends owed; the ink is read, never the core's claim."""
    net = bank8.netlist()
    near, far, *_ = next(g for g in required_groups(bank8.model) if len(g) == 2 and all(p.value in net.placed for p in g))
    near, far = near.value, far.value
    cut = replace(net, placed={p: v for p, v in net.placed.items() if p != far})
    owed = [(n, f) in _unmarked(bank8.model, x) for x in (net, cut) for n, f in ((near, far), (far, near))]
    assert owed == [False, False, True, True]


def test_a_second_path_between_two_ports_is_a_connection_drawn_twice(bank8):
    page, i = _wire_between_ports(bank8)
    wire = bank8.drawings[page].wires[i]
    (ax, ay), (bx, by) = wire.points[0], wire.points[-1]
    detour = DrawnWire("again", ((ax, ay), (ax + 8, ay), (ax + 8, by), (bx, by)), wire.style)
    planted = bank8.patched(page, wires=(*bank8.drawings[page].wires, detour))
    assert bank8.count("CONNECTION_DRAWN_TWICE", planted) > bank8.count("CONNECTION_DRAWN_TWICE")


def _overlap(bank8, *, dot: bool):
    """The build with a wire laid collinear over part of a wire between ports (and a junction dot on the run if `dot`), and its two ends."""
    page, i = _wire_between_ports(bank8)
    wire = bank8.drawings[page].wires[i]
    (x1, y1), (x2, y2) = wire.points[-2:]
    a, b = (x1 + (x2 - x1) // 4, y1 + (y2 - y1) // 4), (x1 + (x2 - x1) * 3 // 4, y1 + (y2 - y1) * 3 // 4)
    drawing = bank8.drawings[page]
    symbols = drawing.symbols
    if dot:
        x, y = (a[0] + b[0]) // 2, (a[1] + b[1]) // 2
        symbols = (*symbols, DrawnSymbol("planted-dot", "junction-dot", x, y, "R0", outline=Box(x - 1, y - 1, 2, 2)))
    return bank8.patched(page, wires=(*drawing.wires, DrawnWire(wire.net, (a, b), wire.style, net=wire.net)), symbols=symbols), a, b


def test_a_wire_end_lying_along_another_wire_needs_a_dot_at_the_end_itself(bank8):
    """R1861 (CORRECTNESS-PROOF S0 R6, T needs a dot): a dot further along the shared run does not meet the start of the overlap."""
    planted, a, b = _overlap(bank8, dot=True)
    assert sorted(bank8.messages("DANGLING_WIRE_END", planted)) == sorted(f"wire end at {px}, {py}" for px, py in (a, b))


@pytest.mark.rule("DRAWN-NETLIST")
def test_a_dangling_wire_end_names_its_unit_page_and_ports_as_printed(bank8):
    """R5040: the printed finding places the end: the unit's designation, the page's sheet and the ports of the wire's net, never `layout.` ids."""
    planted, a, _ = _overlap(bank8, dot=True)
    found = [
        f for f in drawing_sweep(bank8.model, bank8._net(planted)) if f.code == "DANGLING_WIRE_END" and f.message == f"wire end at {a[0]}, {a[1]}"
    ]
    (one,) = found
    shown = described_parts(one, bank8.model).subjects
    assert shown[0].startswith("unit -U1")
    page, _ = _wire_between_ports(bank8)
    page_text = page_reference_text(bank8.model, layout_of(bank8.model, Page)[page])
    assert f"{page_text} (fransys_el/write.py:0)" in shown, shown
    names = [port_designation(bank8.model, s) for s in one.subjects if s.kind == "port"]
    assert names
    assert all(any(text.startswith(name) for text in shown) for name in names)
    assert not any(text.startswith(("layout.", "unit:")) for text in shown)


def _drop_first(built: Built, wanted, code: str) -> None:
    """Dropping the first symbol `wanted` picks on any page raises `code` over the build's own count."""
    for page, part in built.netlist().pages.items():
        found = [s for s in part.drawing.symbols if wanted(s)]
        if found:
            kept = tuple(s for s in part.drawing.symbols if s is not found[0])
            assert built.count(code, built.patched(page, symbols=kept)) > built.count(code)
            return
    pytest.fail(f"no symbol for {code} in the bank of 40")


def test_a_diagonal_segment_is_not_orthogonal(bank8):
    page, i = _wire_between_ports(bank8)
    wire = bank8.drawings[page].wires[i]
    (ax, ay) = wire.points[0]
    bent = replace(wire, points=((ax, ay), (ax + 8, ay + 8), wire.points[-1]))
    wires = tuple(bent if k == i else w for k, w in enumerate(bank8.drawings[page].wires))
    assert bank8.count("WIRE_NOT_ORTHOGONAL", bank8.patched(page, wires=wires)) > bank8.count("WIRE_NOT_ORTHOGONAL")


def test_a_wire_through_a_body_is_an_overlap(bank8):
    page = next(iter(bank8.drawings))
    drawing = cast("Drawing", bank8.drawings[page])
    body = next(s.outline for s in drawing.symbols if s.outline and s.outline.w > 8)
    y = body.y + body.h // 2
    across = DrawnWire("across", ((body.x - 8, y), (body.x + body.w + 8, y)), drawing.wires[0].style, net=drawing.wires[0].net)
    planted = bank8.patched(page, wires=(*drawing.wires, across))
    before = len(bank8.messages("OVERLAP", bank8.drawings))
    assert len(bank8.messages("OVERLAP", planted)) == before + 1


@pytest.fixture(scope="module")
def relay_loop():
    model = relay_loop_built().model
    with pytest.MonkeyPatch.context() as patch:
        return built_of(model, symbol_kit(model, LIBRARY), patch)


def test_a_pin_whose_power_symbol_is_removed_leaves_its_conductor_undrawn_while_its_partner_keeps_a_symbol(relay_loop):
    """A3: a conductor between two powered pins is drawn only while both stand on their symbols; the bare pin's end is CONNECTION_NOT_DRAWN."""
    net = relay_loop.netlist()
    powered = {port for part in net.pages.values() for port in part.powers}
    ends = [(n.value, f.value) for n, f in far_pins(relay_loop.model, [net.ids[p] for p in net.placed if net.at_home(p)])]
    bare = next(f for n, f in ends if n in powered and f in powered and all(m in powered for m, g in ends if g == f))
    page, part = next((pg, pt) for pg, pt in net.pages.items() if bare in pt.powers)
    kept = tuple(s for s in part.drawing.symbols if not (s.key in drawn_power.POWER_KEYS and s.ports[:1] == (bare,)))
    wires = tuple(w for w in part.drawing.wires if w.id not in _power_lead(part, bare))
    planted = relay_loop.patched(page, symbols=kept, wires=wires)
    assert relay_loop.count("CONNECTION_NOT_DRAWN", planted) > relay_loop.count("CONNECTION_NOT_DRAWN")


def test_a_rail_fed_pin_whose_power_symbol_is_removed_raises_connection_not_drawn(monkeypatch: pytest.MonkeyPatch):
    """NO-INVENTED-INK checker gap: a pin fed by a flagged rail terminal is exempt only while its symbol stands; without it the end is undrawn."""
    d, cab = _hidden_pe_design()
    model = built_once(d, unit_document(cab), fresh=True).model
    built = built_of(model, symbol_kit(model, LIBRARY), monkeypatch)
    net = built.netlist()
    fed = {pin.value for pins in rail_drawn_by(model).values() for pin in pins}
    page, part = next((pg, pt) for pg, pt in net.pages.items() if fed & pt.powers.keys())
    port = next(iter(fed & part.powers.keys()))
    kept = tuple(s for s in part.drawing.symbols if not (s.key in drawn_power.POWER_KEYS and s.ports[:1] == (port,)))
    planted = built.patched(page, symbols=kept, wires=tuple(w for w in part.drawing.wires if w.id not in _power_lead(part, port)))
    assert built.count("CONNECTION_NOT_DRAWN", planted) > built.count("CONNECTION_NOT_DRAWN")


def _power_lead(part: Any, port: Any) -> set[Any]:
    """The ids of the wires that run from `port`'s pin to its power symbol's port point, when the two differ."""
    sym, pin = part.powers[port], part.ports[port]
    return {w.id for w in part.drawing.wires if sym != pin and {w.points[0], w.points[-1]} == {pin, sym}}


def test_a_power_symbol_kept_without_its_lead_raises_power_symbol_not_joined(relay_loop):
    """KI-1284: a Drawing value with a power symbol kept and its pin-to-symbol lead dropped is flagged; the clean build has none."""
    net = relay_loop.netlist()
    page, part, port = next((pg, pt, p) for pg, pt in net.pages.items() for p in pt.powers if _power_lead(pt, p))
    planted = relay_loop.patched(page, wires=tuple(w for w in part.drawing.wires if w.id not in _power_lead(part, port)))
    assert relay_loop.count("POWER_SYMBOL_NOT_JOINED") == 0
    assert relay_loop.count("POWER_SYMBOL_NOT_JOINED", planted) > 0


def _hidden_pe_design(*, rail: bool = True) -> tuple[Any, Any]:
    """A motor cabled to a declared PE strip (a rail unless `rail` is off) and a 24 V lamp, built with `[export] hide_pe`: PE is in no drawn net."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    x0 = d.terminal_strip("X3", "DEMO-TB-2.5-TWIN")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    pe = d.terminal_strip("PE", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 2, bridged=True, rail=fr.PE if rail else None)
    with d.group("FAN", "Fan"):
        q1, f1, m1 = (d.device(t, k) for t, k in (("Q1", "DEMO-CTR-3P-24"), ("F1", "DEMO-OVERLOAD-3P"), ("M1", "DEMO-MOTOR-4KW")))
        w1 = d.cable("W1", "DEMO-CBL-4G1.5")
        fr.series(ac, q1.main, f1.main, wire=(BK, 2.5))
        w1.core(GNYE, pe[1].outer, m1.motor.PE)
        fr.series(f1.main, w1, m1.motor)
    fr.earth(pe[1].inner)
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
    live, zero = x1.run("24V", 2, bridged=True, rail=fr.L_PLUS), d.terminal_strip("X2", "DEMO-TB-2.5", 4).run("0V", 2, bridged=True, rail=fr.M)
    dc = d.dc_supply("24VDC", plus=live[1], minus=zero[1], voltage=24)
    fr.series(dc.plus, d.device("H1", "DEMO-LAMP-24").lamp, dc.minus, wire=(BU, 0.75))
    return d, cab


def test_every_port_the_reader_spells_is_in_a_drawn_net_with_pe_hidden(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """el-0136: a marker or a power lead is spelled only for a port of a drawn net, with `[export] hide_pe` leaving the PE ports in no drawn net."""
    asked: list[tuple[Any, Id[Terminal]]] = []
    spell = drawn_identity_module.net_text
    for module in (read_markers_module, draw_power_module):
        monkeypatch.setattr(module, "net_text", lambda m, p: (asked.append((m, p)), spell(m, p))[1])
    (tmp_path / "fransys.toml").write_text("[export]\nhide_pe = true\n")
    d, cab = _hidden_pe_design()
    built_once(d, unit_document(cab), settings=fr.settings(tmp_path / "fransys.toml"), fresh=True)
    assert asked
    assert [p for m, p in asked if drawn_net_of(m, p) is None] == []


def test_an_off_stub_whose_printed_text_differs_by_one_character_is_not_read(bank40):
    """S2b: a stub counts only where its whole text is drawn at its port; one character off is REFERENCE_NOT_READABLE and the stub is unread."""
    net = bank40.netlist()
    for page, part in net.pages.items():
        for i, symbol in enumerate(part.drawing.symbols):
            record = next(
                (
                    r
                    for k, r in net.records.items()
                    if r.star is StarKind.OFF and r.page == page and net.markers.get(k) == (page, (symbol.x, symbol.y))
                ),
                None,
            )
            if record is None or dict(symbol.slots).get(MARKER_SLOT) is None:
                continue
            slots = tuple((k, v + "x") if k == MARKER_SLOT else (k, v) for k, v in symbol.slots)
            symbols = tuple(replace(s, slots=slots) if j == i else s for j, s in enumerate(part.drawing.symbols))
            planted = bank40.patched(page, symbols=symbols)
            assert bank40.count("REFERENCE_NOT_READABLE", planted) > bank40.count("REFERENCE_NOT_READABLE")
            assert record.id.value not in bank40._net(planted).markers
            return
    pytest.fail("no read off stub in the bank of 40")


def test_a_conductor_stub_read_on_another_nets_ink_is_unreadable(bank40):
    """R4134: a stub moved onto another net's wire is REFERENCE_NOT_READABLE, naming both nets."""
    net = bank40.netlist()
    assert drawn_references.reference_findings(net) == ()
    key, record = next((k, r) for k, r in net.records.items() if r.star is StarKind.OFF and net.markers.get(k) and r.pairs)
    page, port = net.markers[key][0], record.port.value
    own = {net.union.find(at) for at in net.placed[port] if at[0] == page}
    node = next(at for ats in net.placed.values() for at in ats if at[0] == page and at[1] in net.pages[page].nodes and net.union.find(at) not in own)
    planted = replace(net, markers={**net.markers, key: node})
    (found,) = drawn_references.reference_findings(planted)
    assert found.code == "REFERENCE_NOT_READABLE"
    assert port in found.message
    assert net.nets[port] in found.message
    assert next(net.nets[p] for p, ats in net.placed.items() if node in ats) in found.message


def _marked(built: Built) -> tuple[Any, Any, list[int]]:
    """A page, the first placed symbol that prints two marking texts, and nothing else."""
    for page, drawing in built.drawings.items():
        for symbol in drawing.symbols:
            marks = [i for i, (slot, text) in enumerate(symbol.slots) if slot.startswith("marking.") and text]
            if len(marks) > 1:
                return page, symbol, marks
    missing = "no symbol with two markings"
    raise AssertionError(missing)


def test_a_drawing_printing_every_pin_marking_as_the_model_gives_it_has_no_printed_text_wrong(card16):
    assert "PRINTED_TEXT_WRONG" not in card16.codes()
    assert card16.netlist().marks


def test_two_pins_with_their_marking_texts_swapped_are_printed_text_wrong(card16):
    page, symbol, (a, b) = _marked(card16)
    slots = list(symbol.slots)
    (sa, ta), (sb, tb) = slots[a], slots[b]
    slots[a], slots[b] = (sa, tb), (sb, ta)
    swapped = replace(symbol, slots=tuple(slots))
    drawing = card16.drawings[page]
    patched = card16.patched(page, symbols=tuple(swapped if s.id == symbol.id else s for s in drawing.symbols))
    found = drawing_sweep(card16.model, card16._net(patched))
    expect_codes(SimpleNamespace(findings=found), "PRINTED_TEXT_WRONG")
    assert sum(f.code == "PRINTED_TEXT_WRONG" for f in found) == 2


def test_a_generic_box_pin_printed_wrong_is_printed_text_wrong(bank8):
    assert "PRINTED_TEXT_WRONG" not in bank8.codes()
    page, box = next(
        (page, s) for page, drawing in bank8.drawings.items() for s in drawing.symbols if s.key == "generic-box" and any(t for _, t in s.slots)
    )
    first = next(i for i, (_, text) in enumerate(box.slots) if text)
    slots = list(box.slots)
    slots[first] = (slots[first][0], slots[first][1] + "X")
    drawing = bank8.drawings[page]
    patched = bank8.patched(page, symbols=tuple(replace(box, slots=tuple(slots)) if s.id == box.id else s for s in drawing.symbols))
    assert [m for m in bank8.messages("PRINTED_TEXT_WRONG", patched) if box.id in m] != []


def _wrong(built: Built, page, **fields) -> list[str]:
    """The PRINTED_TEXT_WRONG messages over `built` with `page`'s drawing changed by `fields`."""
    return built.messages("PRINTED_TEXT_WRONG", built.patched(page, **fields))


def test_two_tags_swapped_are_printed_text_wrong(card16):
    """T2: the TAG texts of two symbols swapped; each prints the other's tag."""
    page, drawing = next((p, d) for p, d in card16.drawings.items() if sum(t.kind == "TAG" for t in d.texts) > 1)
    a, b = [i for i, t in enumerate(drawing.texts) if t.kind == "TAG" and t.owner][:2]
    texts = list(drawing.texts)
    texts[a], texts[b] = replace(texts[a], text=texts[b].text), replace(texts[b], text=texts[a].text)
    assert len(_wrong(card16, page, texts=tuple(texts))) == 2


def test_a_where_line_naming_no_other_placement_is_printed_text_wrong(card16):
    """T5: a terminal placed once owes no where-line, so any WHERE text under its tag is wrong."""
    page, drawing = next(iter(card16.drawings.items()))
    tag = next(t for t in drawing.texts if t.kind == "TAG" and t.owner)
    where = replace(tag, kind="WHERE", text="p9 A1")
    assert len(_wrong(card16, page, texts=(*drawing.texts, where))) == 1


def test_a_frame_label_not_its_units_title_is_printed_text_wrong(card16):
    """T6: the frame of the build prints a label other than its title."""
    page, outline = next((p, o) for p, d in card16.drawings.items() for o in d.outlines)
    label = DrawnText("x", Box(0, 0, 8, 2), "TAG", "NW", outline.id)
    other = replace(card16.drawings[page], outlines=(replace(outline, label=label),))
    assert len(card16.messages("PRINTED_TEXT_WRONG", {**card16.drawings, page: other})) == 1


def test_a_power_symbol_printing_another_potential_is_printed_text_wrong(card16, monkeypatch):
    """A5: a symbol that prints `5V` stands on a net whose potential is `24V` (card16 prints no potential, so the net's is given)."""
    page, symbol = next((p, s) for p, d in card16.drawings.items() for s in d.symbols if s.key in drawn_power.POWER_KEYS)
    monkeypatch.setattr(drawn_printed, "port_power_text", lambda _model, _port: "24V")
    drawing = card16.drawings[page]

    def swapped(text: str) -> list[str]:
        marked = replace(symbol, slots=((symbol.slot_ink[0][0], text),))  # the slot the symbol inks
        return _wrong(card16, page, symbols=tuple(marked if s.id == symbol.id else s for s in drawing.symbols))

    assert len(swapped("5V")) - len(swapped("24V")) == 1  # the other rails print "M", not the patched "24V"


def _ports_of(model, port):
    """The ports of the physical net `port` stands on."""
    physical = net_of(model, port)
    assert physical is not None
    return physical.ports


def _pe_build(*, fresh=False):
    """A pump cabinet with a flagged PE strip: M1 earthed by `fr.earth`, M2 by a conductor to the strip, so two PE nets meet only there."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        pe = d.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 2, bridged=True, rail=fr.PE)
        m1, m2 = d.device("M1", "DEMO-MOTOR-4KW"), d.device("M2", "DEMO-MOTOR-4KW")
    fr.earth(pe[1].inner, m1.motor["PE"])
    fr.series(pe[2].outer, m2.motor["PE"], wire=(GNYE, 2.5))
    return built_once(d, unit_document(cab), fresh=fresh)


def test_two_pe_nets_a_conductor_reaches_from_a_flagged_strip_are_one_net_and_no_short(monkeypatch: pytest.MonkeyPatch):
    """R1937: a real model, no patched net keys: the PE bond merges the nets, so the drawn PE symbols do not short."""
    model = _pe_build().model
    ids = {p.value: p for p in terminals(model)}
    pe = [key for key, one in ids.items() if port_power_kind(model, one) is PowerKind.PE]
    assert len({net_key(model, _ports_of(model, ids[k])) for k in pe}) == 2
    assert len({drawn_power.port_nets(model, ids)[k] for k in pe}) == 1
    built = built_of(model, symbol_kit(model, LIBRARY), monkeypatch)
    assert "DRAWING_SHORTS_NODES" not in built.codes()


def test_every_wire_net_of_a_pe_and_bridged_strip_build_has_ports_to_name(monkeypatch: pytest.MonkeyPatch):
    """FINDING-SUBJECT-NAMES-UNIT: a finding on a PE or bridged-strip wire names its net's ports; `places.ports` holds every wire net."""
    model = _pe_build().model
    net = built_of(model, symbol_kit(model, LIBRARY), monkeypatch).netlist()
    nets = {w.net for part in net.pages.values() for w in part.drawing.wires}
    assert nets
    assert [n for n in nets if not places_of(model, net).ports.get(n)] == []


class _Io(NamedTuple):
    X1: fr.Device
    X2: fr.Device


def _earthed_cabinets(cabinets: int):
    """`cabinets` units, each with two motors whose PE pins their own function's `b.earth` declares, and no flagged rail (R4001)."""
    d = fr.design("demo_parts")
    names = [f"cab-{n}" for n in range(1, cabinets + 1)]
    for n, name in enumerate(names, 1):

        def body(b: fr.Design, n: int = n) -> _Io:
            motors = []
            for k in (1, 2):
                with b.group(f"G{n}{k}", "Group"):
                    motors.append(b.device(f"M{n}{k}", "DEMO-MOTOR-4KW"))
                    fr.earth(motors[-1].motor["PE"])
            return _Io(*motors)

        unit = fr.unit(name, revision=1, interface_version=1, date="2026-10-15", text="First issue", by="XX", title=name, number=f"C-{n}")
        d.add(unit(body), f"U{n}")
    return built_once(d, *(unit_document(name) for name in names)).model


@pytest.mark.parametrize("cabinets", [1, 2])
def test_earth_declared_pe_is_one_bond_class_per_cabinet_with_no_flag(monkeypatch: pytest.MonkeyPatch, cabinets: int):
    """R1962: each cabinet's earth-declared PE nets are one class, two cabinets two; no RAIL_IDENTITY_SHARED."""
    model = _earthed_cabinets(cabinets)
    ids = {p.value: p for p in terminals(model)}
    pe = [key for key, one in ids.items() if port_power_kind(model, one) is PowerKind.PE]
    assert len({net_key(model, _ports_of(model, ids[k])) for k in pe}) == 2 * cabinets
    assert len({drawn_power.port_nets(model, ids)[k] for k in pe}) == cabinets
    built = built_of(model, symbol_kit(model, LIBRARY), monkeypatch)
    assert "RAIL_IDENTITY_SHARED" not in built.codes()


def _group_roots(built: Built) -> dict[Any, list[Any]]:
    """The roots of the drawn reference markers on a node, by reference group, in a union holding only `join_references`' joins."""
    net, markers, union = built.netlist(), layout_of(built.model, LinkMarker), UnionFind()
    drawn_references.join_references(built.model, net.pages, LIBRARY, union)
    found: dict[Any, list[Any]] = {}
    for (page, _), ends in reference_targets(built.model).items():
        for marker, _, group, text in ends:
            for s in net.pages[page].drawing.symbols:
                if s.ports[:1] == (markers[marker].port.value,) and (MARKER_SLOT, text) in s.slots and (s.x, s.y) in net.pages[page].nodes:
                    found.setdefault(group, []).append(union.find((page, (s.x, s.y))))
    return found


def test_the_references_join_the_markers_through_reference_targets_alone(bank40, monkeypatch: pytest.MonkeyPatch):
    """R2: the drawn markers of one reference group are one piece; with no candidate ends the lexicon joins nothing."""
    joined = _group_roots(bank40)
    assert any(len(roots) > 1 for roots in joined.values())
    assert all(len(set(roots)) == 1 for roots in joined.values())
    monkeypatch.setattr(drawn_references, "reference_targets", lambda _: {})
    assert all(len(set(roots)) == len(roots) for roots in _group_roots(bank40).values())


def test_a_terminals_sides_are_joined_by_their_symbol_and_the_poles_of_an_overload_are_not():
    """R2079 G1: both ports at one node of one symbol join; a conductive pole link of a switch stands at two nodes and joins nothing."""
    d = fr.design("demo_parts")
    f1, x1 = d.device("F1", "DEMO-OVERLOAD-3P"), d.terminal_strip("X1", "DEMO-TB-2.5")
    runs = [x1.run(phase, 1) for phase in ("L1", "L2", "L3")]
    fr.series(f1.main, tuple(run[1] for run in runs), wire=(fr.colours.BK, 2.5))
    model = built_once(d).model
    groups = tuple(link_groups(model, lambda role: role.joins_net))
    terminals = terminal_items(model)
    joins = node_joins(symbol_kit(model, LIBRARY), LIBRARY)
    assert {g.item for g in groups} - set(terminals)  # the overload's three pole links are conductive
    assert len(joins) == sum(g.item in terminals for g in groups) > 0


@pytest.mark.parametrize(("bridged", "pairs"), [((2, 6), 4), (False, 0)], ids=["bridged", "plain"])
def test_each_declared_bridge_of_a_strip_is_a_join_pair_and_a_plain_strip_has_none(*, bridged: tuple[int, int] | bool, pairs: int):
    """R1009, R2079 G2: terminals 2 to 6 bridged give four consecutive pairs from `is_bridge` and the conductor's ends; no bridge gives none."""
    d = fr.design("demo_parts")
    d.terminal_strip("X4", "DEMO-TB-2.5", 6, bridged=bridged)
    assert len(drawn_netlist_module._bridges(built_once(d).model)) == pairs


def test_the_reader_spells_two_drawn_nets_a_bridge_joins_as_two_nets():
    """el-0136: a bridge joins two terminals (a run fills one before the next, R5522): one `net_of` net, two drawn nets, each named by its own."""
    d = fr.design("demo_parts", location="HALL")
    d.location("HALL", "Pump hall")
    feed = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
    zero = d.terminal_strip("X2", "DEMO-TB-2.5").run("0V", bridged=True)
    for tag in ("S1", "S2", "S3"):
        fr.series(feed, d.device(tag, "DEMO-MCB-C6").element, zero, wire=(BU, 0.5))
    built = built_once(d)
    assert "FUNCTION_HALF_CONNECTED" not in {f.code for f in built.findings}
    model = built.model
    for port in terminals(model):
        if drawn := drawn_net_of(model, port):
            assert net_text(model, port) == net_key(model, drawn.ports)
    joined = {n.ports for p in terminals(model) if (n := net_of(model, p))}
    assert any(len({net_text(model, p) for p in net} - {""}) > 1 for net in joined)


class _Open(NamedTuple):
    pass


@fr.unit("demo-trace", revision=1, interface_version=1, date="2026-11-16", text="first", by="AB")
def _trace_board(u: Any) -> _Open:
    pcb = u.device("A1", "DEMO-PCB-IO")
    h1, h2 = (u.device(name, "DEMO-LAMP-24", parent=pcb) for name in ("H1", "H2"))
    u._engine.node("n1", h1["1"], h2["1"])  # a net with no conductor: the board's trace (KI-1041)
    fr.series(h1["2"], h2["2"], wire=("BU", 0.5))  # a drawn page: the lamps stand at home
    return _Open()


def test_a_conductorless_board_net_is_drawn_by_the_standard_routing() -> None:
    """R2620, R1219: a board's trace between two drawn ports is routed or falls back to a reference, so none counts CONNECTION_NOT_DRAWN."""
    d = fr.design("demo_parts")
    d.add(_trace_board, "U1")
    built = built_once(d, unit_document("demo-trace"))
    codes = [f.code for f in fr.check(built)]
    assert "CONNECTION_NOT_DRAWN" not in codes
    assert "INK_WITHOUT_CONDUCTOR" not in codes  # a board trace is a conductor (R2626)
    assert "SET_WITHOUT_PAGE" not in codes
    assert len(drawn_physical_nets(built.model)) == 2  # the trace and the series wire are both nets the drawing joins


def test_ink_without_conductor_is_an_error_and_the_write_is_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """INK-CHECKS-ERROR (R5716): a build with ink stock reports the code at ERROR, so `fr.write` raises."""
    monkeypatch.setattr(drawn_nets_module, "ink_without_conductor", lambda _m, _n: (drawn_finding("INK_WITHOUT_CONDUCTOR", (), "planted"),))
    expect_codes(result := _pe_build(fresh=True), "INK_WITHOUT_CONDUCTOR")
    assert [f.severity.name for f in fr.check(result) if f.code == "INK_WITHOUT_CONDUCTOR"] == ["ERROR"]
    with pytest.raises(fr.BuildFailedError):
        fr.write(result, tmp_path / "out")


_ORDER = ("a.A1", "a.A2", "b.B1", "b.B2", "c.C1", "c.C2")


class _Open(NamedTuple):
    """A unit with no boundary device to hand back."""


def _plugs_case(*, plugs: int, pins: int) -> fr.BuildResult:
    @fc_unit("plug-parent")
    def parent(u: fr.Design) -> _Open:
        multi = u.device("U9", "MATE-MULTI")
        plug_list = [u.device(None, "MATE-CONN-6", name=f"plug{n}") for n in range(plugs)]
        for pin, spec in enumerate(_ORDER[:pins], 1):
            fn, port = spec.split(".")
            if plugs == 3:  # a chain device pin, plug0, plug1, plug2: no pin takes more than two conductors
                fr.series(getattr(multi, fn)[port], *(plug[str(pin)] for plug in plug_list), wire=(BU, 0.5))
                continue
            for plug in plug_list:
                fr.series(plug[str(pin)], getattr(multi, fn)[port], wire=(BU, 0.5))
        return _Open()

    d = fr.design("demo_parts", "mate_parts")
    return fr.build(d, unit_document(d.add(parent, "U1")))


@folded
def _forced_loss_case(plugs: int, pins: int) -> tuple[tuple[Any, ...], tuple[tuple[str, Any], ...]]:
    """The arguments of `lay_out_drawn` for `plugs` plugs wired to the first `pins` pins of one device, and every pin of that set.

    Built once per session; the pins are those `lay_out_core` hands `solve` for the plugs' set.
    """

    args, parts = [], []
    with pytest.MonkeyPatch.context() as mp:
        for target, into in (("fransys._layout_core.lay_out_drawn", args), ("fransys_el.lay_out_core.solve", parts)):
            real = cast("Any", importlib.import_module(target.rpartition(".")[0]))
            real = getattr(real, target.rpartition(".")[2])
            mp.setattr(target, lambda *a, real=real, into=into: (into.append(a), real(*a))[1])
        _plugs_case(plugs=plugs, pins=pins)
    own = next(a[0] for a in parts if any("/plug" in s.id for s in a[0].symbols))
    return args[0], tuple((n.id, pin) for n in own.nets for pin in n.pins)


@cache
def _correctness_codes() -> Callable[[str], bool]:
    """Whether a code is correctness class: the class table `internal/finding_classes.toml` and every registered ERROR (R2774)."""
    from finding_rise import CLASSES, classify, registered_errors

    classes, errors = tomllib.loads(CLASSES.read_text(encoding="utf-8")), registered_errors()
    return lambda code: classify(code, classes, errors) == "correctness"


def _lost(shape: tuple[int, int], net_id: str, pin: Any) -> list[str]:
    """Every correctness-class finding of `lay_out_on_core` (render included) after the router loses `pin` of net `net_id` (R2622, R2774)."""
    real = loop_stage.route_pages
    fired: list[Refused] = []

    def lose(placement: Any, cut: Any, prob: Any, options: Any, laid: Any) -> Any:
        routes = real(placement, cut, prob, options, laid)
        skip = pin.sym not in {s.id for s in prob.symbols} or lost_key(net_id, (pin,)) in laid.lost
        if skip:
            return routes
        fired.append(Refused(net_id, (pin,)))
        return replace(routes, failed=(*routes.failed, fired[-1]))

    case = _forced_loss_case(*shape)[0][0]  # asked before the patch: the door refuses a build asked under one
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(loop_stage, "route_pages", lose)
        found = [f"{f.code}: {f.message}" for f in lay_out_on_core(case, LIBRARY)[1] if _correctness_codes()(f.code)]
    assert fired, f"the forced loss of {pin.sym}.{pin.pin} never fired: the patch missed the router the loop calls"
    return found


PROPERTY_SHAPES = [(2, 2), (2, 3), (2, 4), (2, 5), (2, 6), (3, 2), (3, 3), (3, 4)]
PROPERTY_STOCKED = ("CONNECTION_NOT_ACCOUNTED", "TEXT_HIDES_TEXT")  # the codes with a `[fallback_property]` key in tests/ratchets.toml


def _property_failures(shape: tuple[int, int]) -> tuple[int, list[tuple[str, set[str]]]]:
    """(the shape's case count, each failing case's line with its finding codes)."""
    cases = _forced_loss_case(*shape)[1]
    lost = ((f"{shape} {net_id} {pin.sym}.{pin.pin}", _lost(shape, net_id, pin)) for net_id, pin in cases)
    return len(cases), [(f"{line}: {found}", {f.split(":")[0] for f in found}) for line, found in lost if found]


@pytest.mark.rule("REFERENCE-PAIR")
@pytest.mark.skipif(not os.environ.get("FALLBACK_PROPERTY"), reason="run by `just fallback-property` and the daily sweep (R2624)")
@pytest.mark.private_input  # reads internal/finding_classes.toml (R462)
def test_no_conductor_end_is_undrawn_after_any_single_lost_pin() -> None:
    """R2583(2), R2624(2), R4121: every single lost pin of the plugs' set, plug or device, of each pool shape.

    A code with a `[fallback_property]` key holds that many failing cases (a case counts once per code, it only falls); any other code holds none.
    """
    results = [_property_failures(shape) for shape in PROPERTY_SHAPES]
    failed = [case for _, cases in results for case in cases]
    labels = ["FAILED" if codes - set(PROPERTY_STOCKED) else "STOCKED" for _, codes in failed]
    lines = [
        "",
        f"FALLBACK-CASES {sum(n for n, _ in results)}",
        *(f"FALLBACK-{label} {line}" for label, (line, _) in zip(labels, failed, strict=True)),
    ]
    print("\n".join(lines))  # noqa: T201 - the recipe reads these
    assert [line for line, codes in failed if codes - set(PROPERTY_STOCKED)] == []
    for code in PROPERTY_STOCKED:
        check_stock(f"fallback_property {code}", sum(code in codes for _, codes in failed), stock("fallback_property", code))


@pytest.mark.private_input  # reads internal/finding_classes.toml (R462)
def test_a_lost_plug_pin_whose_trunk_lives_on_is_accounted() -> None:
    """KI-1678 (R5962): the arrow end at a lost plug pin keeps its live pin of the lane, so the loss stays accounted."""
    ((net_id, pin),) = [(n, p) for n, p in _forced_loss_case(2, 6)[1] if "/plug0/fn/x1 6 " in p.sym and p.pin == "in"]
    assert _lost((2, 6), net_id, pin) == []


class _Pe(NamedTuple):
    pe: fr.TerminalBlock


def _joined_cabinets(first: str):
    """Two units, each with an earthed flagged PE terminal (R4001) and an earthed motor, the terminals joined by a GNYE core; `first` goes first."""
    d = fr.design("demo_parts")
    pes = {}
    for tag in (first, "B" if first == "A" else "A"):

        def body(u: fr.Design, tag: str = tag) -> _Pe:
            fr.earth(u.device(f"M{tag}", "DEMO-MOTOR-4KW").motor["PE"])
            pe = u.terminal_strip(f"X{tag}", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=True).run("PE", 1, rail=fr.PE)[1]
            fr.earth(pe)
            return _Pe(pe)

        unit = fr.unit(f"cab-{tag}", revision=1, interface_version=1, date="2026-10-15", text="First issue", by="XX", title=tag, number=tag)
        pes[tag] = d.add(unit(body), f"{tag}1").pe
    d.cable("W1", "DEMO-CBL-4G1.5", length_m=3).core(GNYE, pes["A"], pes["B"])
    return built_once(d, unit_document("cab-A"), unit_document("cab-B")).model


@pytest.mark.parametrize("first", ["A", "B"])
def test_a_pe_net_spanning_two_cabinets_is_one_bond_class_whatever_the_port_order(first: str):
    """R3940: the earthed PE terminals and motors of two cabinets joined by a PE core are one class, in either order of the ports."""
    model = _joined_cabinets(first)
    ids = {p.value: p for p in terminals(model)}
    pe = [key for key, one in ids.items() if port_power_kind(model, one) is PowerKind.PE]
    assert len(pe) >= 4
    forward = drawn_power.port_nets(model, ids)
    assert len({forward[k] for k in pe}) == 1
    assert drawn_power.port_nets(model, dict(reversed(list(ids.items())))) == forward


TRUTH_CODES = {"INK_WITHOUT_CONDUCTOR", "DANGLING_WIRE_END", "CONNECTION_NOT_DRAWN", "DRAWING_SHORTS_NODES", "MISSING_JUNCTION_DOT"}
Tree = tuple[tuple[int, int], ...]
Case = tuple[str, int, Tree]


def _trees(pins: int) -> list[Tree]:
    """Every spanning tree of `pins` labelled pins as edge tuples (3, 16, 125 for 3, 4, 5 pins)."""
    found = []
    for pick in itertools.combinations(itertools.combinations(range(pins), 2), pins - 1):
        union: UnionFind[int] = UnionFind()
        for a, b in pick:
            union.union(a, b)
        if len({union.find(p) for p in range(pins)}) == 1:
            found.append(pick)
    return found


def _pin(d: fr.Design, name: str, kind: str, strip: Any = None):
    """One pin of a net: an external one-pin device, the coil of a relay, or a point of a terminal strip."""
    if kind == "strip":
        return strip[int(name[1:]) + (5 if name[0] == "B" else 0)].inner
    with d.group(name, name):
        if kind == "box":
            return d.device(name, None, terminals=("P",), external=True)["P"]
        coil = d.device(name, "DEMO-RLY-2CO-24").coil
        d.unused(coil["A2"])  # a real coil is wired at A1 here and A2 is declared open: no half-connected function
        return coil["A1"]


@folded
def _truth_build(kind: str, pins: int, tree: Tree) -> Built:
    """One net of `pins` pins wired as `tree`, drawn beside a second two-pin net, through the real route and draw."""
    d = fr.design("demo_parts")
    strip = d.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 8) if kind == "strip" else None
    ends = [_pin(d, f"A{i + 1}", kind, strip) for i in range(pins)]
    other = [_pin(d, f"B{i + 1}", kind, strip) for i in range(2)]
    with d.group("W", "Wires"):
        for a, b in tree:
            fr.series(ends[a], ends[b], wire=(BU, 0.75))
        fr.series(other[0], other[1], wire=(BU, 0.75))
    model = fr.build(d).model
    with pytest.MonkeyPatch.context() as patch:
        return built_of(model, box_kit(model), patch)


CAPACITY = {
    "box": 2,
    "coil": 2,
    "strip": 2,
}  # the conductors a point of each kind takes (R4279, R4280)


def _fits(kind: str, tree: Tree) -> bool:
    """A real point takes at most its part's conductors, so a tree keeps every pin's degree within it."""
    return max(Counter(pin for edge in tree for pin in edge).values()) <= CAPACITY[kind]


def _legal(kind: str, pins: int, step: int) -> list[Case]:
    return [(kind, pins, tree) for tree in [t for t in _trees(pins) if _fits(kind, t)][::step]]


TRUTH_CASES = [c for kind in ("box", "coil", "strip") for c in _legal(kind, 3, 1)] + [
    c for kind in ("box", "coil", "strip") for c in _legal(kind, 5, 5 if kind == "strip" else 3)
]


@pytest.mark.parametrize(("kind", "pins", "tree"), TRUTH_CASES, ids=str)
def test_every_nets_drawn_tree_is_true_whatever_its_conductor_tree(kind: str, pins: int, tree: Tree):
    """R4324 (DP-1): no cross-net ink, no dangling leaf, every pin reached."""
    built = _truth_build(kind, pins, tree)
    assert built.codes() & TRUTH_CODES == set()
    assert sum(len(d.wires) for d in built.drawings.values()) >= pins  # the net is drawn: its tree and the second net's wire


def test_the_per_net_property_sees_ink_that_joins_two_nets():
    """Can fail: a wire planted between a port of each net is INK_WITHOUT_CONDUCTOR."""
    built = _truth_build("box", 3, ((0, 1), (1, 2)))
    net = built.netlist()
    page, part = next(iter(net.pages.items()))
    first = next(iter(part.ports))
    other = next(p for p in part.ports if net.net(p) != net.net(first))
    (ax, ay), (bx, by) = part.ports[first], part.ports[other]
    bridge = DrawnWire("bridge", ((ax, ay), (ax, by), (bx, by)), part.drawing.wires[0].style, net=part.drawing.wires[0].net)
    planted = built.patched(page, wires=(*part.drawing.wires, bridge))
    assert built.count("INK_WITHOUT_CONDUCTOR") == 0
    assert built.count("INK_WITHOUT_CONDUCTOR", planted) > 0


def _stub_pair(port: str, far: str) -> Any:
    return SimpleNamespace(port=Id(kind="port", value=port), far=Id(kind="port", value=far))


def test_two_pairs_of_one_off_stub_are_each_counted_at_their_own_port(monkeypatch):
    """R4931: a stub's later pair is stubbed and lined by its own port, not by the record's port."""
    page: Any = Id(kind="page", value="p1")
    record = SimpleNamespace(star=StarKind.OFF, page=page, port=Id(kind="port", value="a"), pairs=(_stub_pair("a", "x"), _stub_pair("b", "y")))
    net = netlist({}, markers={"k": (page, (0, 0))}, records=cast("Any", {"k": record}), lined={"a": "LA", "b": "LB"})
    assert drawn_nets_module._stubbed(net) == {("a", "x"), ("b", "y")}
    monkeypatch.setattr(drawn_netlist_module, "pin_owner", lambda *_: {})
    net = drawn_netlist_module.with_lines(net, cast("Any", None), cast("Any", None), {})
    assert net.stub_lines == {(page, "LA"), (page, "LB")}


def _drawn_netlist(fx):
    """A clean build raises none of the sweep's codes; a wire, a junction dot or ink planted wrong raises its own, drawn right none."""
    bank8 = fx("bank8")
    assert bank8.codes() & CODES == set()
    page, i = _wire_between_ports(bank8)
    wires = tuple(w for k, w in enumerate(bank8.drawings[page].wires) if k != i)
    assert bank8.count("CONNECTION_NOT_DRAWN", bank8.patched(page, wires=wires)) > bank8.count("CONNECTION_NOT_DRAWN")
    _drop_first(fx("bank40"), lambda s: s.key == "junction-dot", "MISSING_JUNCTION_DOT")
    for code, geometry in INK_CASES:  # a four-way with no dot, a dot on a crossing, a wire over a pin tip: one finding each; drawn right, none
        found = _ink(*geometry)
        assert len(found) == (code is not None)
        if code:
            expect_codes(SimpleNamespace(findings=found), code)


def _spare_terminals(_fx):
    """Spare terminals leave the problem and one INFO names them; the wired terminals stay drawn."""
    model = planted_model()
    problem, skipped = build(model, symbol_kit(model, LIBRARY), house(), LIBRARY)
    drawn = {s.id for s in problem.symbols}
    assert not {sid(model, t) for t in ("2.terminal", "3.terminal")} & drawn
    assert {sid(model, t) for t in ("1.terminal", "U1-1.terminal")} <= drawn
    assert len([s for s in skipped if s.reason == SPARE_TERMINAL]) >= 1
    (found,) = [f for f in skipped_findings(model, skipped) if f.code == "SPARE_TERMINALS"]
    assert found.severity is Severity.INFO
    assert str(len(found.subjects)) in found.message


def _no_silent_drop(_fx):
    """A relay wired to nothing is left off the page with a WARNING naming it; the wired ones are not named."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("R", "Relays"):
        k1, k2, _k3 = (d.device(f"K{i}", "DEMO-RLY-2CO-24") for i in (1, 2, 3))
    fr.series(k1.coil["A1"], k2.coil["A1"], wire=(BU, 0.75))
    fr.series(k1.coil["A2"], k2.coil["A2"], wire=(BU, 0.75))
    found = [f for f in fr.check(built_once(d, unit_document(cab))) if f.code == "FUNCTION_NOT_WIRED"]
    named = {f.message.split()[3] for f in found}
    assert all(f.severity is fr.Severity.WARNING for f in found)
    assert "K3:coil" in named
    assert not {"K1:coil", "K2:coil"} & named


class _Bare(NamedTuple):
    pass


def _declared_unused(_fx):
    """A function declared `unused=` is listed as spare (INFO) and not warned; the same function undeclared is FUNCTION_NOT_WIRED."""

    def built(*, declared: bool) -> fr.BuildResult:
        @fr.unit("io", revision=1, interface_version=1, date="2026-11-01", text="x", by="AB")
        def unit(u: Any) -> _Bare:
            board = u.device("B1", "DEMO-PCB-IO")
            u.device("A1", "DEMO-IO-2X", parent=board, interface=("x1",), unused=("x2",) if declared else False)
            return _Bare()

        d = fr.design("demo_parts")
        d.add(unit, "U1")
        return fr.build(d, unit_document("io"))

    def warned(r: fr.BuildResult) -> list[Any]:
        return [f for f in r.findings if f.code == "FUNCTION_NOT_WIRED" and "A1:x2" in f.message]

    listed = built(declared=True)
    assert warned(listed) == []
    assert [f.severity for f in listed.findings if f.code == "SPARE_FUNCTIONS"] == [fr.Severity.INFO]
    assert len(warned(built(declared=False))) == 1


def _left_out_listed(fx):
    """What a drawing leaves out is listed: spare terminals, a relay on no net, a declared unused function."""
    _spare_terminals(fx)
    _no_silent_drop(fx)
    _declared_unused(fx)


def _drawing_subject(_fx):
    """Every terminal symbol and every owned text of a drawing has a subject."""
    _, drawings, subjects = subjects_built()
    terminals = [s.id for d in drawings.values() for s in d.symbols if s.key == "terminal"]
    owners = [t.owner for d in drawings.values() for t in d.texts if t.owner is not None]
    assert terminals
    assert owners
    assert set(terminals) | set(owners) <= set(subjects)


def _drawn_ledger(_fx):
    """The required ends are local: the ends of a scope are those of its two halves; each wire is two rows in the whole scope."""
    model = subjects_built()[0]
    scope = tuple(terminals(model))
    ends = lambda s: Counter(e for e in required_drawn(model, s) if isinstance(e, ConductorEnd))  # noqa: E731 - one-line lambda inside the case
    assert ends(scope) == ends(scope[: len(scope) // 2]) + ends(scope[len(scope) // 2 :])
    rows = Counter(e.conductor for e in ends(scope).elements())
    assert rows
    assert all(rows[c] == (0 if is_bridge(model, c) else 2) for c in conductors(model))


def _core_account(_fx):
    """An end that no carrier stands for is a finding; named by a stub pair, it is accounted."""
    a, b = PinRef("a", "e"), PinRef("b", "e")
    nets = ((), {a: "n", b: "n"}, {"a": 1, "b": 1})
    stubs = (Marker("n", RefKind.STUB, 1, 0, 0, a, far=(b,), ref=0), Marker("n", RefKind.STUB, 1, 0, 0, b, far=(a,), ref=0))
    assert [f.code for f in account_findings([(a, b)], (), (), (), nets)] == ["CONNECTION_NOT_ACCOUNTED"]
    assert account_findings([(a, b)], (), (), stubs, nets) == ()


def _where_wired(_fx):
    """Every item a conductor reaches has a drawn symbol, on the smallest stock build (`test_drawn_subjects._built`)."""
    model, drawings, subjects = subjects_built()
    wired = {item_of_port(model, e.port) for e in required_drawn(model, tuple(terminals(model))) if isinstance(e, ConductorEnd)}
    drawn = {function_item(model, subjects[s.id]) for d in drawings.values() for s in d.symbols if s.id in subjects}
    assert len(wired) >= 4
    assert wired <= drawn


def _net_declared(_fx):
    """A declared net whose ports fall in two physical nets warns once, naming it; a wired one is silent (stock `built_once`, four lamps)."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        p1, p2, p3, p4 = (d.device(f"P{i}", "DEMO-LAMP-24") for i in (1, 2, 3, 4))
    fr.series(p1["1"], p2["1"], wire=(BU, 0.5), node="N1")
    fr.series(p1["2"], p2["2"], wire=(BU, 0.5), node="N2")
    fr.series(p3["1"], p4["1"], wire=(BU, 0.5), node="N2")
    fr.series(p3["2"], p4["2"], p1["1"], wire=(BU, 0.5))  # the lamps' return rail is N1: each lamp closes its circuit
    built = built_once(d, unit_document(cab))
    found = [f for f in fr.check(built) if f.code == "NODE_UNREALISED"]
    expect_codes(built, "NODE_UNREALISED")
    assert [("N2" in f.message, "N1" in f.message) for f in found] == [(True, False)]


def _box_contact(_fx):
    """A box device's contact stands in the circuit it switches and prints the box's tag (the field case's own built plant)."""
    for test in (
        box_case.test_the_contact_stands_in_k1s_circuit_and_shows_the_boxs_position,
        box_case.test_the_contact_prints_its_item_tag_over_the_boxs_cell,
    ):
        test()


def _same_page_black_box_wire(fx):
    """A black box and a device on one page are joined by a drawn wire, with no stub."""
    same_page_case.test_a_same_page_black_box_is_joined_by_a_drawn_wire_and_no_stub(fx("tmp_path"))


@pytest.mark.rule("G01-CONNECTED")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(_drawn_netlist, marks=pytest.mark.rule("DRAWN-NETLIST"), id="DRAWN-NETLIST"),
        pytest.param(_left_out_listed, marks=pytest.mark.rule("LEFT-OUT-LISTED"), id="LEFT-OUT-LISTED"),
        pytest.param(_drawing_subject, marks=pytest.mark.rule("DRAWING-SUBJECT"), id="DRAWING-SUBJECT"),
        pytest.param(_drawn_ledger, marks=pytest.mark.rule("DRAWN-LEDGER"), id="DRAWN-LEDGER"),
        pytest.param(_core_account, marks=pytest.mark.rule("CORE-ACCOUNT"), id="CORE-ACCOUNT"),
        pytest.param(_where_wired, marks=pytest.mark.rule("WHERE-WIRED"), id="WHERE-WIRED"),
        pytest.param(_net_declared, marks=pytest.mark.rule("NET-DECLARED"), id="NET-DECLARED"),
        pytest.param(_box_contact, marks=pytest.mark.rule("BOX-CONTACT"), id="BOX-CONTACT"),
        pytest.param(_same_page_black_box_wire, marks=pytest.mark.rule("SAME-PAGE-BLACK-BOX-WIRE"), id="SAME-PAGE-BLACK-BOX-WIRE"),
    ],
)
def test_connected(case: Callable[[Callable[[str], Any]], None], request: pytest.FixtureRequest) -> None:
    """G01: each member's planted defect is found and the same input drawn right is clean (`ratchets.toml [law-members]`)."""
    case(request.getfixturevalue)
