"""Field case: a cabinet unit placed in a design reports readability for a set nobody prints.
The bug: `fr.readability` returned a row for set 1, and a look finding named its page, though no document prints it.
Fixed by model-0201 (`printed_drawing_sets` is the one fact; amends 0182 and layout-0179)."""

import tempfile
from pathlib import Path
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES

from fransys_model.layout import DrawingSet, Page, layout_of

_UNIT: dict[str, Any] = {
    "revision": 1,
    "interface_version": 1,
    "date": "2026-01-01",
    "text": "first",
    "by": "AB",
}
_LOOK_CODES = {"WIRE_OVER_LABEL", "LONE_CELL"}


class _Io(NamedTuple):
    K1: Any


@fr.unit("cab", **_UNIT)
def _cab(c: Any) -> _Io:
    k1 = c.device("K1", "DEMO-RLY-2CO-24", interface=("coil",))
    h1 = c.device("H1", "DEMO-LAMP-24")
    psu = c.device("G1", "DEMO-PSU-24")
    for a, b in (
        (getattr(psu.output, "+"), k1.coil.A1),
        (k1.coil.A2, getattr(psu.output, "-")),
        (getattr(psu.output, "+"), k1.co_1[11]),
        (k1.co_1[14], h1.lamp[1]),
        (h1.lamp[2], getattr(psu.output, "-")),
    ):
        fr.series(a, b, wire=("RD", 50))
    return _Io(K1=k1)


@pytest.fixture(scope="module")
def built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(_cab, "U1")
    root = Path(tempfile.mkdtemp())
    (root / "c.md").write_text("# c\n", encoding="utf-8")
    return fr.build(d, fr.document("cab", "cab", pages=CABINET_PAGES, cover=root / "c.md"))


def _sets(built: fr.BuildResult) -> tuple[set[int], set[int]]:
    """The numbers of the sets some document prints, and those of the unprinted ones."""
    sets = layout_of(built.model, DrawingSet).values()
    printed = {s.number for s in sets if s.unit is not None}
    return printed, {s.number for s in sets if s.unit is None}


def test_readability_has_no_row_for_a_set_nobody_prints(built: fr.BuildResult) -> None:
    printed, other = _sets(built)
    pages = layout_of(built.model, Page)
    sets = {layout_of(built.model, DrawingSet)[pages[row.page].drawing_set].number for row in fr.readability(built).pages}
    assert sets == printed
    assert not other & sets


def test_no_look_finding_names_a_page_of_an_unprinted_set(built: fr.BuildResult) -> None:
    """No look finding names a page of the unprinted set."""
    assert not {f.code for f in built.findings if f.code in _LOOK_CODES}
