"""Field case: bare wires between connectors of two sibling boards, each added with from_release=True, at the design root.
The bug: no printed page holds the wires, and nothing is raised.
Fixed by R6917: the set that holds both ends draws the boundary pins and the wires."""

from __future__ import annotations

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _expected_codes import expect_codes
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES

from fransys_model.derive import port_designation
from fransys_model.derive.document_sets import printing_document, set_context
from fransys_model.layout import DrawingSet, Page, layout_of

pytestmark = pytest.mark.rule("REPLICA-SET")


class _Board(NamedTuple):
    j1: fr.Device


@fr.unit("demo-lamp-board", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _board(c: fr.Design) -> _Board:
    j1 = c.device("J1", "DEMO-CONN-2P", interface=True)
    lamp = c.device("H1", "DEMO-LAMP-24")
    fr.series(j1.x1[1], lamp.lamp[1])
    fr.series(lamp.lamp[2], j1.x1[2])
    return _Board(j1)


def _build(tmp_path: Path, preset: tuple[fr.PageKind, ...], *, at_cabinet: bool, elsewhere: bool = False) -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    one, two = (d.add(_board, name, from_release=True) for name in ("U1", "U2"))
    fr.series(one.j1.x1[1], two.j1.x1[1])
    fr.series(one.j1.x1[2], two.j1.x1[2])
    (tmp_path / "c.md").write_text("# Plant\n", encoding="utf-8")
    subject = d.location("FIELD", "field") if elsewhere else d.location("CAB", "cabinet") if at_cabinet else None
    return fr.build(d, fr.document("subject", subject, pages=preset, cover=tmp_path / "c.md"))


@pytest.mark.parametrize(
    ("preset", "at_cabinet"),
    [(CABINET_PAGES, True), (SYSTEM_PAGES, False)],
)
def test_a_printed_page_of_the_container_draws_both_wires(tmp_path: Path, preset: tuple[fr.PageKind, ...], *, at_cabinet: bool) -> None:
    result = _build(tmp_path, preset, at_cabinet=at_cabinet)
    model = result.model
    sets, pages, drawn = layout_of(model, DrawingSet), layout_of(model, Page), drawn_pages(model)
    held = [
        sets[pages[page].drawing_set]
        for page in pages
        if page in drawn and {"-U1-J1", "-U2-J1"} <= {t.text.splitlines()[0] for t in drawn[page].texts}
    ]
    assert [s for s in held if set_context(s) is None and printing_document(model, s.unit, s.location)]
    # no where-text names a page of a released unit: none of them is in this document
    tags = [t.text.splitlines() for page in drawn for t in drawn[page].texts if t.text.startswith("-U")]
    assert tags
    assert all(lines[-1] == "DEMO-CONN-2P" for lines in tags)
    assert [f.code for f in result.findings if f.code in {"CONNECTION_NOT_DRAWN", "UNPRINTED_SET"}] == []


def test_a_wire_no_printed_page_can_hold_is_not_drawn(tmp_path: Path) -> None:
    result = _build(tmp_path, CABINET_PAGES, at_cabinet=False, elsewhere=True)
    expect_codes(result, "CONNECTION_NOT_DRAWN")
    lost = [f.message for f in result.findings if f.code == "CONNECTION_NOT_DRAWN"]
    assert len(lost) == 4
    assert all("add a document that prints the place" in message for message in lost)


@pytest.mark.parametrize("rail", [False, True], ids=["loose-device", "rail-terminal"])
def test_a_wire_leaving_a_released_unit_for_a_loose_end_needs_a_printed_page(tmp_path: Path, *, rail: bool) -> None:
    """R6978: a rail symbol on an unprinted page draws nothing either."""
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    pin = d.add(_board, "U1", from_release=True).j1.x1[2]
    if rail:
        fr.series(pin, d.terminal_strip("X1", "DEMO-TB-2.5").run("0V", 1, rail=fr.M)[1].inner)
    else:
        fr.series(pin, d.device("H2", "DEMO-LAMP-24").lamp[1])
    (tmp_path / "c.md").write_text("# Plant\n", encoding="utf-8")
    field = fr.document("FIELD", d.location("FIELD", "field"), pages=CABINET_PAGES, cover=tmp_path / "c.md")
    result = fr.build(d, field)
    expect_codes(result, "CONNECTION_NOT_DRAWN", "UNPRINTED_SET")
    lost = [port_designation(result.model, f.subjects[0]) for f in result.findings if f.code == "CONNECTION_NOT_DRAWN"]
    assert sorted(lost) == (["-U1-J1:2"] if rail else ["-H2:1", "-U1-J1:2"])  # the board pin's end, in both
