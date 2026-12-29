"""Field case: a system with a lamp pair in each of two locations, and a document for each location.
The bug: its wire-label and designation lists also name the other location's items and wire.
Ruled by R7181 LISTS-COVER-THE-SETS (designer 2026-12-28): a list covers what the document's drawing sets draw."""

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
from fransys.colours import BK


class _Box(NamedTuple):
    strip: fr.TerminalStrip


def test_a_location_documents_lists_name_only_what_it_draws(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    here, there = d.location("C1", "Here"), d.location("C2", "There")
    for place, tags in ((here, ("H1", "H2")), (there, ("H7", "H8"))):
        a, b = (d.device(tag, "DEMO-LAMP-24", location=place) for tag in tags)
        fr.series(a.lamp[1], b.lamp[1], wire=(BK, 0.5))
    pages = (fr.PageKind.SCHEMATIC, fr.PageKind.WIRE_LABEL_LIST, fr.PageKind.DESIGNATION_LIST)
    docs = (fr.document(name, place, pages=pages) for name, place in (("C1", here), ("C2", there)))
    fr.write(fr.build(d, *docs), tmp_path / "out", intermediates=tmp_path / "inter")
    (typ,) = (tmp_path / "inter").glob("C1*.typ")
    source = typ.read_text(encoding="utf-8")
    assert 'text("-H1:1 -H2:1")' in source  # the wire-label list
    assert 'text("+C1-H2")' in source  # the designation list
    assert [tag for tag in ("H7", "H8") if f"-{tag}" in source] == []


@fr.unit("demo-box", revision=1, interface_version=1, date="2026-10-15", text="First issue", by="XX", title="Box", number="P-9")
def _box(d: fr.Design) -> _Box:
    strip = d.terminal_strip("X1", "DEMO-TB-2.5", 1, interface=(1,))
    fr.series(d.device("H11", "DEMO-LAMP-24").lamp[1], strip[1].inner, wire=(BK, 0.5))
    return _Box(strip)


def test_a_location_documents_lists_leave_out_a_units_inner_wire(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    here, field = d.location("C1", "Here"), d.location("F1", "Field")
    box = d.add(_box, "U1", location=here)
    fr.series(box.strip[1].outer, d.device("H21", "DEMO-LAMP-24", location=field).lamp[1], wire=(BK, 0.5))
    pages = (fr.PageKind.SCHEMATIC, fr.PageKind.WIRE_LABEL_LIST, fr.PageKind.DESIGNATION_LIST)
    docs = (fr.document("F1", field, pages=pages), fr.document("box", "demo-box", pages=pages))
    fr.write(fr.build(d, *docs), tmp_path / "out", intermediates=tmp_path / "inter")
    source = next((tmp_path / "inter").glob("F1*.typ")).read_text(encoding="utf-8")
    assert 'text("+F1-H21")' in source
    assert "-U1-H11" not in source


def test_a_location_or_group_document_with_no_drawing_page_lists_what_stands_there(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    here, field = d.location("C1", "Here"), d.location("F1", "Field")
    with d.group("G1", "Lamps") as group:
        box = d.add(_box, "U1", location=here)
        fr.series(box.strip[1].outer, d.device("H21", "DEMO-LAMP-24", location=field).lamp[1], wire=(BK, 0.5))
    pages = (fr.PageKind.WIRE_LABEL_LIST, fr.PageKind.DESIGNATION_LIST)
    docs = (fr.document(name, at, pages=pages) for name, at in (("C1", here), ("G1", group.id)))
    fr.write(fr.build(d, *docs), tmp_path / "out", intermediates=tmp_path / "inter")
    for name in ("C1", "G1"):
        source = next((tmp_path / "inter").glob(f"{name}*.typ")).read_text(encoding="utf-8")
        assert "U1-H11" in source  # the unit's inner wire and item
    assert 'text("+F1-H21")' not in next((tmp_path / "inter").glob("C1*.typ")).read_text(encoding="utf-8")
