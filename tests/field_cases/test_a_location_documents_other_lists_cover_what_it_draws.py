"""Field case: a PLC card in C2, a cable from C2 to F1 and a unit in C1 feeding a lamp in F1; a document per location.
The bug: a location's lists name what its pages do not draw, miss a drawn core or a wire from a unit's outer end.
LIST: a list covers what the drawings draw, or, with no drawing page, what stands there (R7233, R7255)."""

from typing import NamedTuple

import fransys as fr
import pytest
from _factory import folded
from fransys.colours import BK, BU

from fransys_model import derive


class Box(NamedTuple):
    X1: fr.TerminalStrip


@fr.unit("demo-lamp-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _box(u):
    x1, j1 = u.terminal_strip("X1", "DEMO-TB-2.5", 2, interface=True), u.device("J1", "DEMO-CONN-4P")
    fr.series(x1[1].inner, j1.x1[1], wire=(BK, 0.5))
    return Box(x1)


@folded
def _listed(page: fr.PageKind = fr.PageKind.SCHEMATIC) -> dict[str, dict[str, list[str]]]:
    d, wire = fr.design("demo_parts"), (BK, 0.5)
    c1, c2, f1 = d.location("C1", "One"), d.location("C2", "Two"), d.location("F1", "Field")
    psu = d.device("G1", "DEMO-PSU-24", location=c2)
    feed = d.terminal_strip("X1", "DEMO-TB-2.5", location=c2).run("24V", 2, bridged=True)
    fr.series(getattr(psu.output, "+"), feed, wire=(BU, 0.75))
    d.dc_supply("24VDC", plus=feed[1], minus=getattr(psu.output, "-"), voltage=24)
    a1, w1 = d.device("A1", "DEMO-PLC-DI-16", location=c2), d.cable("W1", "DEMO-CBL-3X0.34", length_m=5)
    fr.series(feed[2], w1, d.device("S1", "DEMO-PB-NC", location=f1).sw, w1, a1.di_1, wire=wire)
    fr.series(d.device("H1", "DEMO-LAMP-24", location=c1).lamp[1], d.device("X5", "DEMO-CONN-4P", location=c1).x1[1], wire=wire)
    w3, box = d.cable("W3", "DEMO-CBL-3X0.34", length_m=5), d.add(_box, "U1", location=c1)
    fr.series(box.X1[1], w3, d.device("H2", "DEMO-LAMP-24", location=f1).lamp, w3, box.X1[2], wire=wire)
    fr.series(box.X1[1].outer, d.device("H3", "DEMO-LAMP-24", location=f1).lamp[1], wire=wire)
    model = fr.build(d, *(fr.document(n, at, pages=(page,)) for n, at in (("C1", c1), ("C2", c2), ("F1", f1), ("U1", "demo-lamp-box")))).model

    def names(items) -> list[str]:
        return [derive.printed_designation(model, item) for item in items]

    return {
        doc.name: {
            "plc": names(table.item for table in derive.document_plc_tables(model, doc.id)),
            "terminal": names(derive.document_scope(model, doc.id).strips),
            "connector": names(derive.document_scope(model, doc.id).connector_items),
            "cable and core": names(derive.document_scope(model, doc.id).listed_cables),
            "ring-out": [f"{row.from_} {row.to}" for row in derive.ring_out_rows(model, doc.id)],
        }
        for doc in derive.document_rows(model)
        if doc.location
    }


@pytest.mark.parametrize(
    ("listed", "expected"),
    [
        ("plc", {"C1": [], "C2": ["-A1"], "F1": []}),
        ("terminal", {"C1": [], "C2": ["-X1"], "F1": ["-U1-X1", "-X1"]}),
        ("connector", {"C1": ["-X5"], "C2": [], "F1": []}),
        ("cable and core", {"C1": [], "C2": ["-W1"], "F1": ["-W1", "-W3"]}),
    ],
)
def test_a_location_documents_list_covers_what_it_draws(listed: str, expected: dict[str, list[str]]) -> None:
    assert {name: lists[listed] for name, lists in _listed().items()} == expected


_C2 = ["-G1:+ -X1:24V:1", "+C2-X1:24V:2 +F1-S1:A", "+C2-A1:1 +F1-S1:B", "-X1:24V:1 -X1:24V:2"]
_F1 = ["-H3:1 +C1-U1-X1:1", *_C2[1:3], "+C1-U1-X1:1 +F1-H2:1", "+C1-U1-X1:2 +F1-H2:2"]
_BARE_C1 = ["+F1-H3:1 -U1-X1:1", "-H1:1 -X5:1", "-U1-J1:1 -U1-X1:1", "+C1-U1-X1:1 +F1-H2:1", "+C1-U1-X1:2 +F1-H2:2"]


@pytest.mark.parametrize(("page", "c1"), [(fr.PageKind.SCHEMATIC, ["-H1:1 -X5:1"]), (fr.PageKind.WIRE_LABEL_LIST, _BARE_C1)])
def test_a_ring_out_sheet_covers_its_documents_wires_and_cores(page: fr.PageKind, c1: list[str]) -> None:
    f1 = [*_F1, _C2[3]] if page is fr.PageKind.SCHEMATIC else _F1  # a drawn copy of -X1 lists its whole strip (R7233.3)
    assert {name: lists["ring-out"] for name, lists in _listed(page).items()} == {"C1": c1, "C2": _C2, "F1": f1}


def test_a_wire_from_a_units_outer_terminal_is_on_its_locations_wire_labels() -> None:
    d = fr.design("demo_parts")
    f1, box = d.location("F1", "Field"), d.add(_box, "U1")
    fr.series(box.X1[1].outer, d.device("H3", "DEMO-LAMP-24", location=f1).lamp[1], wire=(BK, 0.5))
    model = fr.build(d, *(fr.document(n, at, pages=(fr.PageKind.SCHEMATIC,)) for n, at in (("F1", f1), ("U1", "demo-lamp-box")))).model
    rows = derive.document_wire_rows(model, next(row.id for row in derive.document_rows(model) if row.name == "F1"))
    assert [f"{row.from_} {row.to}" for row in rows] == ["-H3:1 -U1-X1:1"]
