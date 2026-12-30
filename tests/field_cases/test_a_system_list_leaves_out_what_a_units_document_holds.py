"""Field case: a system document beside unit documents: a PLC card in one unit, a unit nested in it with no document.
LIST (R7450): a system list leaves out what a unit with its own document holds; over all documents no row is lost or doubled."""

from collections import Counter
from functools import partial
from typing import NamedTuple

import fransys as fr
from _factory import folded
from fransys.colours import BK

from fransys_model import derive

_WIRE = (BK, 0.5)
_unit = partial(fr.unit, revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")


class _Box(NamedTuple):
    X1: fr.TerminalStrip


def _strip(u) -> _Box:
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5", 4, interface=True)
    fr.series(x1[3].inner, x1[4].inner, wire=_WIRE)
    return _Box(x1)


@_unit("demo-card-box")
def _cards(u):
    box = _strip(u)
    fr.series(box.X1[1].inner, u.device("A1", "DEMO-PLC-DI-16").di_1, wire=_WIRE)
    u.add(_unit("demo-leaf")(_strip), "N1")
    return box


@folded
def _rows(*subjects: str) -> tuple[Counter[object], set[object], Counter[object], list[tuple[str, str, str]]]:
    d = fr.design("demo_parts")
    d.project(title="Levels", number="P-1", customer="Example Co", revision=1, author="AB")
    d.revision(1, date="2026-01-01", text="First issue", created="AB")
    a, b, w1 = d.add(_cards, "U1"), d.add(_unit("demo-lamp-box")(_strip), "U2"), d.cable("W1", "DEMO-CBL-3X0.34", length_m=5)
    fr.series(a.X1[1].outer, w1, b.X1[1].outer, wire=_WIRE)
    fr.series(a.X1[2].outer, b.X1[2].outer, wire=_WIRE)
    pages = (fr.PageKind.WIRE_LABEL_LIST,)
    model = fr.build(d, fr.document("SYS", None, pages=pages), *(fr.document(n, n, pages=pages) for n in subjects)).model
    ids = [row.id for row in derive.document_rows(model)]
    wires: Counter[object] = Counter(row.conductor for i in ids for row in derive.document_wire_rows(model, i))
    listed: set[object] = {row.item for i in ids for row in derive.document_designation_rows(model, i)}
    listed |= {(t.item, r.channel) for i in ids for t in derive.document_plc_tables(model, i) for r in t.rows}
    system = next(row.id for row in derive.document_rows(model) if row.name == "SYS")
    shown = [(row.designation, row.reference, row.description) for row in derive.document_designation_rows(model, system)]
    return wires, listed, Counter(row.join for i in ids for row in derive.ring_out_rows(model, i)), shown


def test_unit_documents_and_the_system_list_hold_every_row_once() -> None:
    whole, split = _rows(), _rows("demo-card-box", "demo-lamp-box")
    assert set(split[0].values()) == {1}
    units = {row for row in split[3] if row[0] in ("-U1", "-U2")}
    assert units == {("-U1", "-U1", "demo-card-box")}  # one row for a unit with several roots, none beside a root row
    assert (set(split[0]), split[1] - {None}, split[2]) == (
        set(whole[0]),
        whole[1],
        whole[2],
    )
    names = [row[0] for row in split[3]]
    assert "-U2-X1" in names  # a unit with one root keeps its row
    assert "-U1-A1" not in names
