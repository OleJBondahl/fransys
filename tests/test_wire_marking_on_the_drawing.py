"""Each wire's colour and size on its pin's own lead or a run between dots (WIRE-MARKING), from a built design."""

import tempfile
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Any

import fransys as fr
from _factory import folded
from _model_build_cover import CABINET_PAGES
from fransys import _layout_core
from fransys.colours import BU, WH
from fransys_el import drawn_sweep, lay_out_core
from fransys_el.drawn_printed import marks_read, stated, wire_texts
from kit import Kit

from fransys_layout.core.geometry import overlaps
from fransys_model.kernel import Draft, render_id
from fransys_model.vocab import PageKind
from fransys_model.vocab.tables import documents

if TYPE_CHECKING:
    from collections.abc import Callable

    import pytest
    from fransys_el.drawn_netlist import Netlist

    from fransys_layout.drawing import DrawnSymbol
    from fransys_model.kernel import Finding, Model

_SAME, _DIFFER = (WH, 0.5), (BU, 1)


def _build(second: Any, *, backwards: bool = False) -> fr.BuildResult:
    """Contact 61-62 feeds two coils, the wires of the second in `second`; both pairs return to one supply pin."""
    with tempfile.TemporaryDirectory() as tmp:
        (cover := Path(tmp) / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
        d = fr.design("demo_parts", location="CAB")
        dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output)
        s1, k1, k2 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("K1", "DEMO-CTR-3P-24"), d.device("K2", "DEMO-CTR-3P-24")
        fr.series(dc.plus, s1.brk, k1.coil, dc.minus, wire=_SAME)
        fr.series(s1.brk, k2.coil, dc.minus, wire=second)
        draft = d.draft()
        if backwards:  # the same records, arriving last first
            kit = Kit(__file__)
            kit.draft = Draft()
            kit.add(*reversed(list(draft.records())))
            draft = kit.draft
        return fr.build(fr.parts("demo_parts"), draft, fr.document("cab", d.location("CAB", "Cabinet"), pages=CABINET_PAGES, cover=cover))


_built = folded(_build)


def _marks(result: fr.BuildResult) -> list[str]:
    (drawing,) = result.drawings.values()
    return sorted(s.slots[0][1] for s in drawing.symbols if s.key == "wire-marking")


def _unmarked(result: fr.BuildResult) -> list[str]:
    return sorted(f.message.split(" is not marked")[0] for f in result.findings if f.code == "WIRE_UNMARKED")


def test_a_lead_shared_by_differing_wires_stays_bare_and_each_is_marked_at_its_other_pin() -> None:
    """Fails if the lead of S1:62 prints either of its two wires, or a wire left out is not said."""
    result = _built(_DIFFER)
    assert _marks(result) == ["BU 1", "BU 1", "WH 0.5", "WH 0.5"]  # +, K1's return, K2's feed and return
    assert _unmarked(result) == [f"the wire from -{end}" for end in ("G1:- to -K1:A2", "G1:- to -K2:A2", "K1:A1 to -S1:62")]


def test_equal_wires_share_one_text_on_a_lead_and_both_sides_of_a_reference_pair_are_marked() -> None:
    """Fails if a shared lead is left bare or marked twice, or one side of a reference pair has no text."""
    result = _built(_SAME)
    assert _marks(result) == ["WH 0.5"] * 5  # +, S1:62, both returns at the coils, and the two returns' one lead at G1:-
    assert _unmarked(result) == []


def test_the_order_of_the_records_moves_no_marking() -> None:
    """Fails if a marking's place or a finding follows the order the records arrived in."""
    plain, backwards = _built(_DIFFER), _built(_DIFFER, backwards=True)
    assert (backwards.drawings, _unmarked(backwards)) == (plain.drawings, _unmarked(plain))


def _relays(odd: Any) -> fr.BuildResult:
    """Six relays chained coil pin to coil pin, the last wire of the A2 chain in `odd`."""
    with tempfile.TemporaryDirectory() as tmp:
        (cover := Path(tmp) / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
        d = fr.design("demo_parts", location="CAB")
        relays = [d.device(f"K{n}", "DEMO-RLY-2CO-24") for n in range(6)]
        for n, (a, b) in enumerate(pairwise(relays)):
            fr.series(a.coil.A1, b.coil.A1, wire=_SAME)
            fr.series(a.coil.A2, b.coil.A2, wire=odd if n == 4 else _SAME)
        return fr.build(fr.parts("demo_parts"), d.draft(), fr.document("cab", d.location("CAB", "Cabinet"), pages=CABINET_PAGES, cover=cover))


def _net(second: Any, monkeypatch: pytest.MonkeyPatch, build: Callable[[Any], fr.BuildResult] = _build) -> tuple[Model, Netlist, tuple[Finding, ...]]:
    """A fresh build's model and drawn netlist, as the sweep reads them, and its findings."""
    caught: list[tuple[Model, Netlist]] = []
    original = drawn_sweep.printed_findings
    monkeypatch.setattr(drawn_sweep, "printed_findings", lambda model, net: caught.append((model, net)) or original(model, net))
    result = build(second)  # not `_built`: the spy must see the build
    return *caught[-1], result.findings


def _retouched(net: Netlist, change: Callable[[list[DrawnSymbol]], list[DrawnSymbol]]) -> Netlist:
    """`net` with its one page's wire markings replaced by `change` of them."""
    ((page, part),) = net.pages.items()
    marks = [s for s in part.drawing.symbols if s.key == "wire-marking"]
    symbols = (*(s for s in part.drawing.symbols if s.key != "wire-marking"), *change(marks))
    return replace(net, pages=frozendict({page: replace(part, drawing=replace(part.drawing, symbols=symbols))}))


def left_out(model: Model, net: Netlist, findings: tuple[Finding, ...]) -> set[object]:
    """The wires drawn on a page that are neither marked there nor named by WIRE_UNMARKED."""
    wires = wire_texts(model)
    marked = {(page, conductor) for page, _, _, sides, _ in marks_read(net) for conductor in stated(wires, sides)[1]}
    drawn = set()
    for page, part in net.pages.items():
        points = {point for edge in part.graph.edges for point in edge}
        held = ((at, wires.get(net.ids[port], {})) for port, at in (*part.ports.items(), *part.mating.items()))
        drawn |= {(page, c) for at, one in held if at in points for c, text in one.items() if text is not None}
    assert marked
    assert drawn
    said = {subject for f in findings if f.code == "WIRE_UNMARKED" for subject in f.subjects}
    return {conductor for _, conductor in drawn - marked} - said


def test_the_read_back_reports_a_changed_text_and_a_marking_on_a_neighbours_lead(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fails if a marking that is not its own lead's wires' is read back clean."""
    model, net, _ = _net(_DIFFER, monkeypatch)

    def codes(changed: Netlist) -> list[str]:
        return [f.code for f in drawn_sweep.printed_findings(model, changed)]

    assert codes(net) == []
    renamed = _retouched(net, lambda m: [replace(m[0], slots=(("mark", "BK 9"),)), *m[1:]])
    one, other = sorted((s for s in next(iter(net.pages.values())).drawing.symbols if s.key == "wire-marking"), key=lambda s: s.slots)[::3]
    moved = _retouched(net, lambda m: [replace(s, slot_ink=other.slot_ink) if s == one else s for s in m if s != other])
    assert codes(renamed) == codes(moved) == ["PRINTED_TEXT_WRONG"]


def test_a_run_between_two_dots_is_marked_only_where_its_whole_piece_agrees(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fails if a chain of equal wires stays bare, a dot run is read back dirty, or one odd wire leaves a run of its piece marked."""
    dots = []
    for odd in (_SAME, _DIFFER):
        model, net, findings = _net(odd, monkeypatch, _relays)
        assert [f.code for f in drawn_sweep.printed_findings(model, net)] == []
        dots.append(sum(len(sides) == 2 for _, _, _, sides, _ in marks_read(net)))
        assert (odd == _SAME) == ("WIRE_UNMARKED" not in {f.code for f in findings})
    assert dots == [6, 3]  # three runs on each chain; the odd wire bares the three of its own


def test_a_wire_with_neither_a_marking_nor_a_finding_is_seen_left_out(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fails if the closure holds with a marking taken off the page."""
    model, net, findings = _net(_SAME, monkeypatch)
    assert left_out(model, net, findings) == set()
    assert left_out(model, _retouched(net, lambda marks: marks[1:]), findings)


def test_each_of_two_documents_over_one_set_marks_clear_of_its_own_texts(monkeypatch: pytest.MonkeyPatch) -> None:
    """R7455 add.6: every document shows every page here, which the API cannot yet say."""
    for module in (lay_out_core, _layout_core):
        monkeypatch.setattr(module, "svg_keys", lambda m, sheet: {d: render_id(sheet.id) + str(n) for n, d in enumerate(documents(m))})
    d = fr.design("demo_parts", location="CAB")
    d.project(title="P", number="P-1", customer="C", author="AB", revision=1)
    d.revision(1, date="2026-01-01", text="x", created="AB")
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output)
    strip = d.terminal_strip("X2", "DEMO-TB-2.5", 8, location=d.location("EXT", "External"))
    for i in range(1, 9):
        coil = d.device(f"K{i}", "DEMO-CTR-3P-24").coil
        fr.series(dc.plus, strip[i], coil, wire=_DIFFER if i % 2 else _SAME)
        fr.series(coil, dc.minus, wire=_SAME)
    result = fr.build(d, *(fr.document(name, None, pages=(PageKind.SCHEMATIC,)) for name in "ab"))
    wheres = []
    for drawings in (result.drawings.values(), result.later_drawings.values()):
        wheres.append(sorted(t.text for page in drawings for t in page.texts if t.kind == "WHERE"))
        marks = [(s.slot_ink[0][1], page.texts) for page in drawings for s in page.symbols if s.key == "wire-marking"]
        assert marks
        assert not [t.text for box, texts in marks for t in texts if overlaps(box, t.box)]
    assert wheres[0] != wheres[1]
