"""Field case: a cabinet joins pins 1 and 2 of a nested unit's interface connector with a jumper.

The wire's level was read from its ends, so the cabinet's page lacked it (R7452); with each pin also wired inside, no page had it (R7498)."""

from collections import Counter
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import system_document, unit_document
from fransys.colours import BU

from fransys_model.derive import inner_wires
from fransys_model.layout import DrawingSet, Page, layout_of
from fransys_model.vocab.tables import units


class _Plug(NamedTuple):
    C: fr.Device


class _Cab(NamedTuple):
    C: fr.Device
    plug: object


def _unit(name: str, body) -> fr.UnitDef[Any]:
    return fr.unit(f"demo-jumpered-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(body)


def _plug(u: fr.Design) -> _Plug:
    return _Plug(u.device("X1", "DEMO-HSG-4F", interface=True))


def _cab(u: fr.Design) -> _Cab:
    a1 = u.add(_unit("plug", _plug), "A1")
    fr.series(a1.C.x1[1], a1.C.x1[2], wire=(BU, 0.5))
    return _Cab(a1.C, a1)


def _wired(printed) -> dict[bool, bool]:
    """Whether each unit's page draws a wire, keyed by whether it is the cabinet's; `printed` picks the unit given a document."""
    design = fr.design("demo_parts")
    cab = design.add(_unit("cab", _cab), "C1")
    result = fr.build(design, unit_document(printed(cab)))
    pages, sets = layout_of(result.model, Page), layout_of(result.model, DrawingSet)
    drawn = ((sets[pages[page].drawing_set].unit, drawing) for page, drawing in result.drawings.items())
    return {units(result.model)[u].parent is None: bool(drawing.wires) for u, drawing in drawn if u}


def test_a_jumper_the_parent_writes_on_a_units_pins_is_drawn_on_the_parents_page_only() -> None:
    assert _wired(lambda cab: cab) == {True: True, False: False}


def test_the_units_page_keeps_the_jumper_when_no_document_prints_the_parents_set() -> None:
    assert _wired(lambda cab: cab.plug) == {False: True}


def test_a_wire_written_above_between_pins_that_are_no_interface_stays_the_units_own() -> None:
    """A narrowing of R7452: only between boundary pins does the writer of a wire count."""

    def cab(u: fr.Design) -> _Cab:
        a1 = u.add(_unit("inside", lambda p: _Plug(p.device("X1", "DEMO-HSG-4F"))), "A1")
        fr.series(a1.C.x1[1], a1.C.x1[2], wire=(BU, 0.5))
        return _Cab(a1.C, a1)

    design = fr.design("demo_parts")
    design.add(_unit("cab", cab), "C1")
    model = fr.build(design).model
    (parent,) = (i for i, unit in units(model).items() if unit.parent is None)
    assert inner_wires(model, parent)


def _box(u: fr.Design) -> _Cab:
    j, k1, k2 = u.device("J1", "DEMO-CONN-4P", interface=True), u.device("K1", "DEMO-RLY-4CO-24"), u.device("K2", "DEMO-RLY-4CO-24")
    x9 = u.terminal_strip("X9", "DEMO-TB-2.5", 1)
    for a, b in ((k1.coil.terminals[0], j.x1[3]), (j.x1[4], k1.coil.terminals[1]), (x9[1].inner, j.x1[1]), (j.x1[2], k2.coil.terminals[0])):
        fr.series(a, b, wire=(BU, 0.5))
    return _Cab(j, None)


def _jumpers(drawing) -> int:
    """The wire chains of a page with both ends on J1's outline: a wire inside the unit leaves J1 once."""
    chains: list[set[tuple[int, int]]] = []
    for wire in drawing.wires:
        ends = {wire.points[0], wire.points[-1]}
        chains = [c for c in chains if not c & ends] + [ends.union(*(c for c in chains if c & ends))]
    boxes = [s.outline for s in drawing.symbols if s.title.endswith("J1") and s.outline]
    return sum(len([1 for x, y in c if b.x <= x <= b.x + b.w and y in (b.y, b.y + b.h)]) == 2 for c in chains for b in boxes)


@pytest.mark.parametrize("plug", ["unmated", "mated"])
@pytest.mark.parametrize(
    ("rack", "writer", "wire"),
    [("", None, (BU, 0.5)), ("R", "R", (BU, 0.5)), ("R", None, (BU, 0.5)), ("", None, fr.BUSBAR)],
    ids=["one level", "one level in a rack", "two levels", "busbar"],
)
def test_the_jumper_on_pins_wired_inside_is_drawn_once_on_its_writers_page(rack: str, writer: str | None, wire, plug: str) -> None:
    def jumper(s, j: fr.Device) -> None:
        fr.series(j.x1[1], j.x1[2], wire=wire)
        if plug == "mated":
            fr.mate(s.device("P1", "DEMO-HSG-4F"), j)

    def placed(u: fr.Design) -> _Cab:
        box = u.add(_unit("box", _box), "N")
        if writer:
            jumper(u, box.C)
        return _Cab(box.C, box)

    d = fr.design("demo_parts")
    d.project(title="t", number="n", customer="c", revision=1, author="a")
    d.revision(1, date="2026-02-02", text="First", created="XX")
    top = d.add(_unit("rack", placed), rack) if rack else placed(d)
    if not writer:
        jumper(d, top.C)
    result = fr.build(d, system_document(), unit_document(top.plug), *([unit_document(top)] if rack else []))
    pages, sets = layout_of(result.model, Page), layout_of(result.model, DrawingSet)
    found = Counter()
    for page, drawing in result.drawings.items():
        unit = sets[pages[page].drawing_set].unit
        found[unit and units(result.model)[unit].key[-2]] += _jumpers(drawing)
    assert "N" in found, found
    assert +found == {writer: 1}, found
