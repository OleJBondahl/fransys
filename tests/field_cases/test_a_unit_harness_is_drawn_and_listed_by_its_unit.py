"""Field case: a harness inside a unit is drawn and listed by the unit's document, never by the system's (R7341)."""

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from _field_shared import core_ends
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES
from fransys.colours import BK, RD

from fransys_model import derive as model_derive
from fransys_model.vocab.tables import documents


class _Board(NamedTuple):
    P1: fr.Device


def _build(cover: Path, *, cable: bool, pages: tuple[fr.PageKind, ...] = SYSTEM_PAGES) -> fr.BuildResult:
    @fr.unit("demo-harness-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
    def board(u: fr.Design) -> _Board:
        harness = u.harness("W1")
        a, b = [u.device(f"P{n}", "DEMO-HSG-4F", parent=harness, contacts="DEMO-CRIMP-F", interface=n == 1) for n in (1, 2)]
        fr.series(a.x1[4], b.x1[4], wire=(RD, 0.5))
        if cable:
            u.cable("W2", "DEMO-CBL-3X0.34", length_m=1, parent=harness).core(1, a.x1[1], b.x1[1])
        return _Board(a)

    d = fr.design("demo_parts")
    d.project(title="Plant", number="P-1", customer="C", author="XX", revision=1)
    d.revision(1, date="2026-12-01", text="first", created="AB")
    placed = d.add(board, "U1")
    fr.series(placed.P1.x1[2], d.device("S1", "DEMO-CONN-2P").x1[1], wire=(BK, 0.5))  # the system's wire, not the harness's
    return fr.build(d, fr.document("unit", placed, pages=pages, cover=cover), fr.document("system", None, pages=SYSTEM_PAGES, cover=cover))


@pytest.fixture
def cover(tmp_path: Path) -> Path:
    (path := tmp_path / "cover.md").write_text("# Cover\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("cable", [False, True], ids=["wires", "cable-and-wires"])
def test_the_unit_document_alone_draws_and_lists_its_harness(*, cable: bool, cover: Path) -> None:
    result = _build(cover, cable=cable)
    assert "CABLE_NOT_SHOWN" not in {f.code for f in fr.check(result)}
    model = result.model
    runs = {d.name: model_derive.harness_runs(model, d.id, model_derive.document_page_kinds(model, d.id)) for d in documents(model).values()}
    assert [block.line for block in runs["unit"] or ()] == ["No part number"]
    assert not runs["system"]
    (unit,) = model_derive.units(model)
    wire = [core_ends(r) for r in model_derive.core_list_rows(model, unit=unit) if r.core is None]
    assert wire == [("-W1-P1:4", "-W1-P2:4")]
    assert not model_derive.core_list_rows(model)
    assert [(r.from_, r.to) for r in model_derive.wire_rows(model)] == [("-S1:1", "-U1-W1-P1:2")]
    (own,) = [d for d in documents(model).values() if d.name == "unit"]
    assert [line.count for line in model_derive.document_bom_lines(model, own.id) if line.mpn == "DEMO-HSG-4F"] == [2]


def test_a_unit_document_without_a_harness_page_warns(cover: Path) -> None:
    (found,) = [f for f in fr.check(_build(cover, cable=False, pages=CABINET_PAGES)) if f.code == "CABLE_NOT_SHOWN"]
    assert "-U1-W1" in found.message
    assert "add PageKind.CORE_LIST" in found.message
