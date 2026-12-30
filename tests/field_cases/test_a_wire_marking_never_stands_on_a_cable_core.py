"""Field case: a pin holds a panel wire (RD 0.5 by its rail) and a core of a black-core cable to a connector in another unit.
The bug: the writer and the read-back left cores out, so the wire's colour and size stood on the core's line. Fixed by R7520."""

import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from fransys_el import drawn_sweep
from fransys_el.drawn_printed import marks_read, wire_texts

from fransys_model.derive import port_designation


class _Far(NamedTuple):
    j: Any


@fr.unit("demo-far", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _far(u: Any) -> _Far:
    return _Far(u.device("J1", "DEMO-CONN-2P", interface=True).x1)


@pytest.mark.parametrize(("end", "shared"), [("terminal", "-X1:1"), ("device", "-K1:A1")])
def test_the_lead_a_core_shares_stays_bare_and_a_marking_planted_there_is_reported(end: str, shared: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fails if the wire's marking stands at the pin that also holds the core, or is read back clean there."""
    caught: list[Any] = []
    original = drawn_sweep.printed_findings
    monkeypatch.setattr(drawn_sweep, "printed_findings", lambda model, net: caught.append((model, net)) or original(model, net))
    with tempfile.TemporaryDirectory() as tmp:
        (cover := Path(tmp) / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
        d = fr.design("demo_parts", location="CAB")
        far = d.add(_far, "U2", location=d.location("EXT", "External"))
        dc, coil = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output), d.device("K1", "DEMO-CTR-3P-24").coil
        pin = d.terminal_strip("X1", "DEMO-TB-2.5", 1)[1].inner if end == "terminal" else coil.A1
        fr.series(dc.plus, pin)
        fr.series(coil.A2, dc.minus)
        cable = d.cable("W1", "DEMO-CBL-8G0.75", length_m=2)
        cable.core(3, pin, far.j[1])  # core 3 is BK
        cable.spare()
        pages = ("cab", d.location("CAB", "Cabinet")), ("demo-far", "demo-far")
        result = fr.build(d, *(fr.document(n, at, pages=CABINET_PAGES, cover=cover) for n, at in pages))
    model, net = caught[-1]
    read = {(text, port_designation(model, p)) for _, text, _, sides, _ in marks_read(net) for side in sides for p in side}
    assert {at for text, at in read if text == "RD 0.5"} == {"-G1:+"}
    assert [f.code for f in result.findings if f.code in {"WIRE_UNMARKED", "PRINTED_TEXT_WRONG"}] == ["WIRE_UNMARKED"]
    page, part = next((p, x) for p, x in net.pages.items() if any(s.key == "wire-marking" for s in x.drawing.symbols))
    wires = wire_texts(model)
    at = next(xy for p, xy in part.ports.items() if None in wires.get(net.ids[p], {}).values() and port_designation(model, net.ids[p]) == shared)
    end_y = next(b if a == at else a for a, b in part.graph.edges if at in (a, b))[1]
    mark = next(s for s in part.drawing.symbols if s.slots == (("mark", "RD 0.5"),))
    box = replace(mark.slot_ink[0][1], x=at[0] + 15, y=(at[1] + end_y - mark.slot_ink[0][1].h) // 2)
    drawing = replace(part.drawing, symbols=(*part.drawing.symbols, replace(mark, slot_ink=(("mark", box),))))
    planted = replace(net, pages=frozendict({**net.pages, page: replace(part, drawing=drawing)}))
    assert [f.code for f in drawn_sweep.printed_findings(model, planted)] == ["PRINTED_TEXT_WRONG"]


def _two_terminals(on: Any, black: str, own: tuple[str, str], far: dict[str, Any]) -> Any:
    """A coil wired from the port `own` of each of two terminals, and a black core or wire between their other ports."""
    strip = on.terminal_strip("X1", "DEMO-TB-2.5", 2)
    for n, port in zip((1, 2), own, strict=True):
        coil = on.device(f"K{n}", "DEMO-CTR-3P-24", **(far if n == 2 else {})).coil
        fr.series(getattr(strip[n], port), coil.A1, wire=("WH", 0.5))
    a, b = (getattr(strip[n], "outer" if port == "inner" else "inner") for n, port in zip((1, 2), own, strict=True))
    if black == "core":
        cable = on.cable("W1", "DEMO-CBL-8G0.75", length_m=2)
        cable.core(3, a, b)
        cable.spare()
    else:
        fr.series(a, b, wire=("BK", 1.5))
    return strip


@pytest.mark.parametrize("black", ["core", "wire"])
@pytest.mark.parametrize(
    ("own", "shape"),
    [(("inner", "inner"), ""), (("outer", "inner"), ""), (("inner", "outer"), ""), (("inner", "inner"), "cut"), (("inner", "inner"), "unit")],
)
def test_a_marking_stands_only_on_a_line_its_wire_runs_on(black: str, own: tuple[str, str], shape: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """R7528. Fails if WH 0.5 stands on the black line between the terminals, is lost from the coils' lines, or is read back clean there."""
    caught: list[Any] = []
    original = drawn_sweep.printed_findings
    monkeypatch.setattr(drawn_sweep, "printed_findings", lambda model, net: caught.append((model, net)) or original(model, net))
    with tempfile.TemporaryDirectory() as tmp:
        (cover := Path(tmp) / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
        d = fr.design("demo_parts", location="CAB")
        ext = d.location("EXT", "External")
        where = [("cab", d.location("CAB", "Cabinet"))]
        if shape == "unit":

            @fr.unit("demo-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
            def box(u: Any) -> _Far:
                return _Far(_two_terminals(u, black, own, {}))

            d.add(box, "U1")
            where = [("demo-box", "demo-box")]
        else:
            _two_terminals(d, black, own, {"location": ext} if shape == "cut" else {})
            where += [("ext", ext)] if shape == "cut" else []
        result = fr.build(d, *(fr.document(n, at, pages=CABINET_PAGES, cover=cover) for n, at in where))
    model, net = caught[-1]
    read = [{port_designation(model, p) for side in sides for p in side} for _, text, _, sides, _ in marks_read(net) if text == "WH 0.5"]
    assert read
    assert all(any("-K" in end for end in ends) for ends in read)
    assert "PRINTED_TEXT_WRONG" not in {f.code for f in result.findings}
    if shape or own != ("inner", "inner"):
        return
    ((page, part),) = net.pages.items()
    (x0, y), (x1, _) = max((sorted(e) for e in part.graph.edges), key=lambda e: e[1][0] - e[0][0])
    mark = next(s for s in part.drawing.symbols if s.slots == (("mark", "WH 0.5"),))
    box = replace(mark.slot_ink[0][1], x=(x0 + x1 - mark.slot_ink[0][1].w) // 2, y=y - 2 - mark.slot_ink[0][1].h)
    drawing = replace(part.drawing, symbols=(*part.drawing.symbols, replace(mark, slot_ink=(("mark", box),))))
    planted = replace(net, pages=frozendict({**net.pages, page: replace(part, drawing=drawing)}))
    assert [f.code for f in drawn_sweep.printed_findings(model, planted)] == ["PRINTED_TEXT_WRONG"]


def test_a_lead_to_a_power_symbol_keeps_its_own_ports_wire(monkeypatch: pytest.MonkeyPatch) -> None:
    """R7528 addition 1. Fails if the wire of the terminal's other port counts on the lead that ends at a power symbol."""
    caught: list[Any] = []
    original = drawn_sweep.printed_findings
    monkeypatch.setattr(drawn_sweep, "printed_findings", lambda model, net: caught.append((model, net)) or original(model, net))
    with tempfile.TemporaryDirectory() as tmp:
        (cover := Path(tmp) / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
        d = fr.design("demo_parts", location="CAB")
        dc, coil = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output), d.device("K1", "DEMO-CTR-3P-24").coil
        pin = d.terminal_strip("X1", "DEMO-TB-2.5", 1)[1]
        fr.series(dc.plus, pin.inner, wire=("BK", 2.5))
        fr.series(pin.outer, coil.A1, wire=("BK", 0.75))
        fr.series(coil.A2, dc.minus)
        result = fr.build(d, fr.document("cab", d.location("CAB", "Cabinet"), pages=CABINET_PAGES, cover=cover))
    model, net = caught[-1]
    read = {(text, port_designation(model, p)) for _, text, _, sides, _ in marks_read(net) for side in sides for p in side}
    assert ("BK 2.5", "-X1:1") in read
    assert not {"PRINTED_TEXT_WRONG", "WIRE_UNMARKED"} & {f.code for f in result.findings}
