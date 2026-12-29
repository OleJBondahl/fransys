"""A unit fed at its connector keeps its rail symbols in its container; refused on main (FED-UNIT-RAILS, R6599)."""

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
from _drawn_pages import drawn_pages
from _model_build_cover import CABINET_PAGES, subject_name
from fransys.colours import BU

from fransys_model.derive import unit_release
from fransys_model.layout import DrawingSet, Page, layout_of

_WIRE = (BU, 0.5)


class _Io(NamedTuple):
    j1: fr.Device


@fr.unit("fed-board", revision=1, interface_version=1, date="2026-12-22", text="First", by="XX", title="Board", number="P-2")
def _board(u: fr.Design) -> _Io:
    j = u.device("J1", "DEMO-IO-2X", interface=True)
    strip = u.terminal_strip("X1", "DEMO-TB-2.5")
    plus, minus = strip.run("P", 1, rail=fr.L_PLUS)[1], strip.run("M", 1, rail=fr.M)[1]
    fr.series(j.x1[1], plus, wire=_WIRE)
    fr.series(j.x1[2], minus, wire=_WIRE)
    for n in range(1, 4):
        with u.group(f"L{n}", f"Lamp {n}"):
            fr.series(plus, u.device(f"H{n}", "DEMO-LAMP-24").lamp, minus, wire=_WIRE)
    u.unused(j.x2)
    return _Io(j)


def _built(tmp: Path, *, contained: bool, cable: bool = False) -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Fed unit", number="P-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-22", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    (tmp / "c.md").write_text("# Cabinet\n", encoding="utf-8")
    subjects = ["fed-board"]
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24")) if contained else None
    board = d.add(_board, "U1")
    if dc is not None:
        subjects.insert(0, cab)
        core = (d.cable("W1", "DEMO-CBL-3X0.34", length_m=5),) if cable else ()
        fr.series(dc.plus, *core, board.j1.x1[1], wire=_WIRE)
        fr.series(board.j1.x1[2], *core, dc.minus, wire=_WIRE)
    return fr.build(d, *(fr.document(subject_name(s), s, pages=CABINET_PAGES, cover=tmp / "c.md") for s in subjects))


def _unit_symbols(built: fr.BuildResult) -> list[str]:
    """The symbol keys on the fed board's own pages."""
    sets, pages = layout_of(built.model, DrawingSet), layout_of(built.model, Page)
    return sorted(
        s.key
        for page, drawing in drawn_pages(built.model).items()
        if (owner := sets[pages[page].drawing_set].unit) is not None and unit_release(built.model, owner).name == "fed-board"
        for s in drawing.symbols
    )


def test_a_container_that_feeds_the_unit_builds_and_the_unit_page_keeps_its_symbols(tmp_path: Path) -> None:
    contained = _built(tmp_path, contained=True)
    assert [f.message for f in contained.findings if f.code == "CONNECTION_NOT_DRAWN"] == []
    alone = _unit_symbols(_built(tmp_path, contained=False))
    assert any(key.startswith("power") for key in alone), "the check would pass over nothing"
    assert [k for k in _unit_symbols(contained) if k.startswith("power")] == [k for k in alone if k.startswith("power")]


def test_a_cable_that_feeds_the_unit_is_named_on_the_schematic(tmp_path: Path) -> None:
    built = _built(tmp_path, contained=True, cable=True)
    printed = [t.text for d in drawn_pages(built.model).values() for t in d.texts]
    printed += [value for d in drawn_pages(built.model).values() for s in d.symbols for _, value in s.slots]
    assert any("-W1" in text for text in printed)


def test_the_cabled_connector_in_the_other_pdf_is_named_by_its_cable_alone(tmp_path: Path) -> None:
    """R7086: a copy in another PDF prints the cable name, no arrow, far tag or position."""
    built = _built(tmp_path, contained=True, cable=True)
    assert "-W1" in [t.text for d in drawn_pages(built.model).values() for t in d.texts if t.kind == "WHERE"]
