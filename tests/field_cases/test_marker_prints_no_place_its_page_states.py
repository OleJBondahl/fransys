"""Field case: a container page scoped to place C1, a unit's boundary strip wired to lamps.
The bug: the stub's far end was printed from the whole path, so the page's own place showed (+C1-U1-X1 for -U1-X1).
Fixed by layout-0121, a link marker on a page prints no place the page already states."""

from typing import TYPE_CHECKING, NamedTuple

import fransys as fr
from _expected_codes import expect_codes
from _model_build_cover import CABINET_PAGES

from fransys_model.derive import item_designation, page_document, set_context
from fransys_model.derive.drawing_text import marker_text
from fransys_model.layout import DrawingSet, LinkMarker, Membership, Page, Shown, layout_of
from fransys_model.vocab.tables import conductors, functions, terminals

if TYPE_CHECKING:
    from pathlib import Path


class _Io(NamedTuple):
    out: fr.TerminalBlock


@fr.unit("demo-strip-box", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _box(u: fr.Design) -> _Io:
    u.location("C1", "Cabinet")
    lamp = u.device("P1", "DEMO-LAMP-24")
    sig = u.terminal_strip("X1", "DEMO-TB-2.5", interface=True).run("SIG", 1)
    fr.series(sig[1].inner, lamp.lamp[1], wire=("WH", 0.75))
    ret = u.terminal_strip("X2", "DEMO-TB-2.5", 1)
    fr.series(ret[1].inner, lamp.lamp[2], wire=("WH", 0.75))
    return _Io(sig[1])


def _build(tmp_path: Path, *, documented: bool = True, from_release: bool = False) -> fr.BuildResult:
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    io = d.add(_box, "U1", from_release=from_release)
    lamp = d.device("H1", "DEMO-LAMP-24")
    fr.series(io.out.outer, lamp.lamp[1], wire=("WH", 0.75))
    x9 = d.terminal_strip("X9", "DEMO-TB-2.5", 2)
    fr.series(x9[1].inner, lamp.lamp[2], wire=("WH", 0.75))
    (tmp_path / "own.md").write_text("# Box\n", encoding="utf-8")
    (tmp_path / "c.md").write_text("# Cabinet\n", encoding="utf-8")
    preset = CABINET_PAGES
    own = fr.document("demo-strip-box", "demo-strip-box", pages=preset, cover=tmp_path / "own.md")
    documents = [own] if documented else []
    return fr.build(d, *documents, fr.document("cabinet", cabinet, pages=preset, cover=tmp_path / "c.md"))


def _container_texts(result: fr.BuildResult) -> list[str]:
    model = result.model
    sets, pages = layout_of(model, DrawingSet), layout_of(model, Page)
    texts = [marker_text(model, None, m) for m in layout_of(model, LinkMarker).values() if set_context(sets[pages[m.page].drawing_set]) is None]
    return [t.lstrip("\u2190\u2192 ") for t in texts]  # the arrow follows the pin side


def test_the_container_page_names_no_pin_inside_a_printed_unit(tmp_path: Path) -> None:
    """R6981: the unit's own page draws the wire to its lamp `-U1-P1`, so the container page names none."""
    result = _build(tmp_path)
    assert _container_texts(result) == []
    assert "CONNECTION_NOT_DRAWN" not in {f.code for f in result.findings}


def _unit_set_conductors(result: fr.BuildResult) -> list[set[str]]:
    """The item designations each conductor drawn on a page of the unit's own set joins."""
    model = result.model
    sets, pages = layout_of(model, DrawingSet), layout_of(model, Page)
    own = {p.id for p in pages.values() if set_context(sets[p.drawing_set]) is not None}
    ends = []
    for row in layout_of(model, Membership).values():
        if row.page in own and row.conductor is not None and row.shown is Shown.DRAWN:
            wire = conductors(model)[row.conductor]
            joined = (functions(model)[terminals(model)[port].function].item for port in (wire.a, wire.b))
            ends.append({item_designation(model, item) for item in joined})
    return ends


def test_a_unit_no_document_prints_is_reported_and_the_container_names_no_inner_pin(tmp_path: Path) -> None:
    """R7200: the unit's own set draws the wire to its lamp; no document prints that set, so UNPRINTED_SET says so."""
    result = _build(tmp_path, documented=False)
    expect_codes(result, "UNPRINTED_SET")
    assert {"U1-P1", "U1-SIG:1"} in _unit_set_conductors(result)
    assert _container_texts(result) == []
    (message,) = [f.message for f in result.findings if f.code == "UNPRINTED_SET"]
    assert "-U1-P1" in message
    assert "demo-strip-box" in message


def test_a_released_unit_is_read_in_its_release_so_the_container_names_no_inner_pin(tmp_path: Path) -> None:
    assert _container_texts(_build(tmp_path, documented=False, from_release=True)) == []


def test_a_unit_page_still_prints_the_whole_path_of_an_end_outside_the_unit(tmp_path: Path) -> None:
    """The unit's page states no place (model-0143): its stub keeps `+C1-H1:1`."""
    model = _build(tmp_path).model
    sets, pages = layout_of(model, DrawingSet), layout_of(model, Page)
    inner = [m for m in layout_of(model, LinkMarker).values() if set_context(sets[pages[m.page].drawing_set]) is not None]
    texts = [marker_text(model, page_document(model, pages[m.page]), m) for m in inner]
    assert [t.lstrip("\u2190\u2192 ") for t in texts] == ["+C1-H1:1"], texts  # the arrow follows the pin side
