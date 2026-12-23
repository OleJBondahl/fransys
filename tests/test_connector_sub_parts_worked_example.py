"""Decision model-0071: a device with connectors X1 and X2, end to end.

The demo part `DEMO-IO-2X` has two connector functions `x1` and `x2`, marked `X1` and `X2`. The
item `A1` at `+B` is wired from two plugs `P1` and `P2` at `+A` by one cable `-W1`, core 1 to
"""

from typing import Any

import fransys as fr
import fransys_parts
import pytest
from _drawn_pages import drawn_pages, markers_in, ref_texts
from _factory import folded
from _model_build_cover import cabinet_document, layout_trigger_document
from fransys_author.design import Design

from fransys_model.derive import item_designation
from fransys_model.derive.queries import connector_rows
from fransys_model.kernel import Severity
from fransys_model.vocab.tables import items

_PROJECT: dict[str, Any] = {
    "title": "Two connectors",
    "number": "P-1071",
    "customer": "Example Co",
    "revision": 1,
    "author": "OJB",
}
_ARROW = "\N{RIGHTWARDS ARROW}"
_CORES = 2


@folded
def _build():
    """The build result; cached so the four tests share one build, called inside each test."""
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_PROJECT)
    d.revision(1, date="2026-09-25", text="First issue", created="XX")
    cabinet, field = d.location("A", "Cabinet"), d.location("B", "Field")
    group = d.group("G", "Pump")
    a1 = d.item("DEMO-IO-2X", designation="A1", at=field, group=group)
    p1 = d.item("DEMO-CONN-2P", designation="P1", at=cabinet, group=group)
    p2 = d.item("DEMO-CONN-2P", designation="P2", at=cabinet, group=group)
    cable = d.cable("DEMO-CBL-4G1.5", designation="W1")
    cable.core(1, p1[1], a1.fn("x1")[1])
    cable.core(2, p2[1], a1.fn("x2")[1])
    return fr.build(parts, d.draft(), layout_trigger_document(), cabinet_document(cabinet), cabinet_document(field))


def _a1(model):
    return next(i for i in items(model).values() if item_designation(model, i.id) == "A1")


def _markers(model):
    """Every drawn marker of every page, in drawn order."""
    return [m for drawing in drawn_pages(model).values() for m in markers_in(drawing)]


def _marker_texts(model) -> list[str]:
    return sorted(value for m in _markers(model) for value in ref_texts(m))


@pytest.mark.rule("WHERE-WIRED")
def test_the_build_completes_and_carries_no_error_finding() -> None:
    """(a) The two connectors of one device build: no `LayoutError`, no ERROR finding."""
    # UNDO: fransys_model/derive/designation.py: `connector_segment`'s last `return` -> `return ""`
    #   (the two connectors collide: the build carries an ERROR finding)
    result = _build()
    severities = {finding.severity for finding in result.findings}
    assert Severity.ERROR not in severities
    assert severities <= {Severity.WARNING, Severity.INFO}
    # WHERE-WIRED: a copy per conductor, each set stubs the ends it holds: two cores, two sets
    assert len(_markers(result.model)) == 2 * _CORES


def test_the_connector_list_names_each_connector_of_the_device_behind_its_tag() -> None:
    """(b) `connector_rows` and the CSV of the connector list print `-A1-X1` and `-A1-X2`."""
    # UNDO: fransys_model/derive/designation.py: `connector_designation` `return
    #   printed_designation(model, item, unit=unit) + segment` -> `return printed_designation(model,
    #   item, unit=unit)` (both rows read `-A1`)
    model = _build().model
    rows = connector_rows(model, _a1(model).id)
    assert [row.designation for row in rows] == ["-A1-X1", "-A1-X2"]
    assert [(row.style, row.pincount) for row in rows] == [("header-2p", 2)] * 2
    assert [[pin.marking for pin in row.pins] for row in rows] == [["1", "2"], ["1", "2"]]


@pytest.mark.rule("DESIGNATION-SCHEME")
def test_the_drawn_pins_of_the_device_name_the_connector() -> None:
    """(c) `A1` is one box tagged `-A1` and its part (CBA5); with two connectors each pin row names its own, `-X1:1` and `-X2:1` (CBA4)."""
    # UNDO: fransys_model/derive/designation.py: `connector_designation` `return printed_designation(model, item, unit=unit) + segment`
    #   -> `return printed_designation(model, item, unit=unit)` (the pin rows of `A1` read `1` and `2` twice)
    pages = drawn_pages(_build().model).values()
    assert {t.text for d in pages for t in d.texts} == {"-A1\nDEMO-IO-2X", "-P1\nDEMO-CONN-2P", "-P2\nDEMO-CONN-2P"}
    assert {tuple(m for _, m in s.texts) for d in pages for s in d.symbols} == {(), ("1", "2"), ("-X1:1", "-X1:2", "-X2:1", "-X2:2")}


@pytest.mark.rule("WHERE-WIRED")
def test_the_two_stubs_on_the_cabinet_side_name_different_connectors_of_the_far_device() -> None:
    """(d) The stubs at `+A` name `-A1-X1:1` and `-A1-X2:1`, `A1`'s connector pins, not bare `-A1`.

    One stub per conductor and set, so `+B` has one stub per core naming `+A-P1:1` and `+A-P2:1`."""
    # UNDO: fransys_model/derive/designation.py: `connector_segment`'s last `return` -> `return ""`
    #   (both connectors print `-A1`: an ERROR finding, and the stub no longer reads `-A1-X1`)
    texts = [t.replace("\N{LEFTWARDS ARROW}", _ARROW) for t in _marker_texts(_build().model)]
    assert texts == [f"-W1 {_ARROW} +A-P1:1", f"-W1 {_ARROW} +A-P2:1", f"-W1 {_ARROW} +B-A1-X1:1", f"-W1 {_ARROW} +B-A1-X2:1"]
