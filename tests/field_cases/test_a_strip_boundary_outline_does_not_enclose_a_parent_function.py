"""Field case: a unit's boundary is a two-terminal strip or a supply's + and - outputs, with a parent lamp wired across them.
The bug: the unit's outline enclosed the parent's lamp, a function that is not the unit's, across both boundary rows.
Fixed by layout-0169, a black box never encloses a function that is not the unit's."""

import tempfile
from pathlib import Path
from typing import Any, NamedTuple
from xml.etree import ElementTree as ET

import fransys as fr
import pytest
from _drawn_facts import box_boxes
from _drawn_pages import drawn_pages
from _model_build_cover import CABINET_PAGES
from fransys import pipeline

from fransys_layout.core.geometry import overlaps, shift
from fransys_layout.core.values import Box
from fransys_model.kernel import render_id
from fransys_model.vocab.tables import units

_UNIT: dict[str, Any] = {
    "revision": 1,
    "interface_version": 1,
    "date": "2026-01-01",
    "text": "first",
    "by": "AB",
}


class _Open(NamedTuple):
    pass


class _Strip(NamedTuple):
    X1: Any


class _Supply(NamedTuple):
    T1: Any


@fr.unit("demo-strip-cab", **_UNIT)
def _strip_cab(u: Any) -> _Strip:
    return _Strip(u.terminal_strip("X1", "DEMO-TB-2.5", 2, interface=True))


@fr.unit("demo-supply-cab", **_UNIT)
def _supply_cab(u: Any) -> _Supply:
    return _Supply(u.device("T1", "DEMO-PSU-24", interface=("output",)))


def _strip_pins(io: Any) -> tuple[Any, Any]:
    return io.X1[1].outer, io.X1[2].outer


def _supply_pins(io: Any) -> tuple[Any, Any]:
    return getattr(io.T1.output, "+"), getattr(io.T1.output, "-")


def _built(cab: Any, pins: Any) -> fr.BuildResult:
    @fr.unit("demo-container", **_UNIT)
    def container(c: Any) -> _Open:
        io = c.add(cab, "U1")
        lamp = c.device("H1", "DEMO-LAMP-24")
        first, second = pins(io)
        fr.series(lamp.lamp[1], first, wire=("WH", 0.5))
        fr.series(lamp.lamp[2], second, wire=("WH", 0.5))
        return _Open()

    d = fr.design("demo_parts")
    d.add(container, "C1", location=None)
    root = Path(tempfile.mkdtemp())
    (root / "c.md").write_text("# c\n", encoding="utf-8")
    cover = fr.document("demo-container", "demo-container", pages=CABINET_PAGES, cover=root / "c.md")
    return fr.build(d, cover)


def test_a_supply_boundary_draws_one_frame_that_holds_the_box() -> None:
    """R7409: the supply's output is its unit's boundary, so the parent page frames the box and wires the lamp to it."""
    result = _built(_supply_cab, _supply_pins)
    assert "CONNECTION_NOT_DRAWN" not in {f.code for f in result.findings}
    (page,) = [d for d in drawn_pages(result.model).values() if d.outlines]
    assert len(page.outlines) == 1
    assert sorted(s.key for s in page.symbols) == ["generic-box", "lamp", "wire-marking", "wire-marking"]


def test_no_parent_function_is_drawn_inside_the_unit_outline() -> None:
    drawings = list(drawn_pages(_built(_strip_cab, _strip_pins).model).values())
    placed = [(drawing, one) for drawing in drawings for one in drawing.outlines]
    assert len(placed) == 2  # the foreign lamp splits the unit's pins: one outline per run
    assert len({id(drawing) for drawing, _ in placed}) == 1
    (drawing,) = {d for d, _ in placed}
    # both outlines are the same unit and each prints its title
    assert len([one for _, one in placed if one.label is not None]) == 2
    # the lamp is the page's one function drawn as a plain two-pin box: the parent's own
    lamps = [one for one in drawing.symbols if one.key == "lamp"]
    assert len(lamps) == 1
    body = shift(box_boxes(("1", "2"))[0], lamps[0].x, lamps[0].y)
    for _, one in placed:
        xs, ys = [x for x, _ in one.points], [y for _, y in one.points]
        box = Box(x=min(xs), y=min(ys), w=max(xs) - min(xs), h=max(ys) - min(ys))
        assert not overlaps(box, body)


@pytest.mark.rule("SVG-IDENTITY")
def test_every_outlines_data_unit_names_a_unit() -> None:
    model = _built(_strip_cab, _strip_pins).model
    named = {dict(one.data).get("unit") for drawing in drawn_pages(model).values() for one in drawing.outlines}
    assert named
    assert named <= {render_id(unit) for unit in units(model)}


def test_every_outline_of_the_page_carries_its_own_id() -> None:
    pages = pipeline._result_svgs(_built(_strip_cab, _strip_pins)).values()
    drawn = [list(ET.fromstring(page).iter()) for page in pages]  # noqa: S314 - this build's own page SVG
    assert any(e.get("class") == "outline" for page in drawn for e in page)
    for page in drawn:
        ids = [e.get("id") for e in page if e.get("id") is not None]
        assert len(ids) == len(set(ids))
        assert all(i and i.split() == [i] for i in ids)
        assert all(e.get("id") for e in page if e.get("class") == "outline")
