"""Field case: a harness at the top level builds, its block is on a page, and page, core list and model agree (R6553).
It was refused outright; lifted without the page its wires were in no drawing and no list."""

import re
from typing import NamedTuple
lazy from collections.abc import Callable
lazy from pathlib import Path

import fransys as fr
import pypdfium2
import pytest
from _expected_codes import expect_codes
from _field_designs import written_pdf
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES
from fransys.colours import BK, RD, WH

from fransys_model import derive as model_derive
from fransys_model.derive.cable_drawing import block_cables, block_wires
from fransys_model.kernel import render_id
from fransys_model.vocab.tables import conductors, documents, items

_PLUG = "DEMO-HSG-4F"
_FRAME_PT = 28  # 10 mm: below it a row is off the frame

type _Pairs = set[frozenset[str]]


def _design() -> fr.Design:
    d = fr.design("demo_parts")
    d.project(title="Plant", number="P-1", customer="C", author="XX", revision=1)
    d.revision(1, date="2026-12-01", text="first", created="AB")
    return d


def _plugs(d: fr.Design, parent: fr.Device, count: int) -> list[fr.Device]:
    return [d.device(f"P{n}", _PLUG, parent=parent, contacts="DEMO-CRIMP-F") for n in range(1, count + 1)]


def _pairs(*ends: tuple[str, str]) -> _Pairs:
    return {frozenset(pair) for pair in ends}


def _bare_cable(d: fr.Design) -> _Pairs:
    cable = d.cable("W1", "DEMO-CBL-3X0.34", length_m=1)
    a, b = d.device("P1", _PLUG), d.device("P2", _PLUG)
    for n in (1, 2, 3):
        cable.core(n, a.x1[n], b.x1[n])
    return _pairs(("-P1:1", "-P2:1"), ("-P1:2", "-P2:2"), ("-P1:3", "-P2:3"))


def _cable_with_connectors(d: fr.Design) -> _Pairs:
    harness = d.harness("W1")
    cable = d.cable("W2", "DEMO-CBL-3X0.34", length_m=1, parent=harness)
    a, b = _plugs(d, harness, 2)
    for n in (1, 2, 3):
        cable.core(n, a.x1[n], b.x1[n])
    return _pairs(("-W1-P1:1", "-W1-P2:1"), ("-W1-P1:2", "-W1-P2:2"), ("-W1-P1:3", "-W1-P2:3"))


def _harness(d: fr.Design) -> _Pairs:
    a, b = _plugs(d, d.harness("W1"), 2)
    fr.series(a.x1[1], b.x1[1], wire=(RD, 0.5))
    fr.series(a.x1[2], b.x1[2], wire=(BK, 0.5))
    return _pairs(("-W1-P1:1", "-W1-P2:1"), ("-W1-P1:2", "-W1-P2:2"))


def _split_harness(d: fr.Design) -> _Pairs:
    a, b, c = _plugs(d, d.harness("W1"), 3)
    fr.series(a.x1[1], b.x1[1], wire=(RD, 0.5))
    fr.series(a.x1[2], c.x1[1], wire=(BK, 0.5))
    return _pairs(("-W1-P1:1", "-W1-P2:1"), ("-W1-P1:2", "-W1-P3:1"))


def _ring(d: fr.Design) -> _Pairs:
    a, b, c = _plugs(d, d.harness("W1"), 3)
    fr.series(a.x1[1], b.x1[1], wire=(RD, 0.5))
    fr.series(b.x1[2], c.x1[1], wire=(BK, 0.5))
    fr.series(c.x1[2], a.x1[2], wire=(WH, 0.5))
    return _pairs(("-W1-P1:1", "-W1-P2:1"), ("-W1-P2:2", "-W1-P3:1"), ("-W1-P1:2", "-W1-P3:2"))


def _within_one_plug(d: fr.Design) -> _Pairs:
    (a,) = _plugs(d, d.harness("W1"), 1)
    fr.series(a.x1[1], a.x1[2], wire=(RD, 0.5))
    return _pairs(("-W1-P1:1", "-W1-P1:2"))


_CASES = [_bare_cable, _cable_with_connectors, _harness, _split_harness, _ring, _within_one_plug]


@pytest.mark.parametrize("case", _CASES, ids=[case.__name__[1:] for case in _CASES])
def test_the_page_the_core_list_and_the_model_agree(case: Callable[[fr.Design], _Pairs], tmp_path: Path) -> None:
    cover = tmp_path / "cover.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    d = _design()
    expected = case(d)
    result = fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover))
    assert not {f.code for f in fr.check(result)} & {"HARNESS_WIRE_MISMATCH", "HARNESS_NOT_DRAWN", "DOCUMENT_NO_TOP_LEVEL_CABLES"}

    model = result.model
    (document,) = documents(model)
    runs = model_derive.harness_runs(model, document, model_derive.document_page_kinds(model, document))
    assert runs is not None
    (block,) = [block for run in runs for block in run.blocks]
    assert case is _bare_cable or [run.heading for run in runs] == ["-W1"]
    subject = next(item for item in items(model) if block.key == render_id(item))
    drawn = [(c.conductor, c.end_a, c.end_b) for cable in block_cables(model, subject, None) for c in cable.cores]
    drawn += [(w.conductor, w.end_a, w.end_b) for w in block_wires(model, subject, None)]
    assert len(drawn) == len(expected)
    assert {(c, frozenset((a, b))) for c, a, b in drawn} == {(c.id, frozenset((c.a, c.b))) for c in conductors(model).values()}

    fr.write(result, tmp_path / "out")
    (cores,) = (tmp_path / "out").rglob("*-cores.csv")
    rows = [line.split(",") for line in cores.read_text(encoding="utf-8").splitlines()[1:]]
    assert len(rows) == len(expected)
    assert {frozenset((row[4], row[5])) for row in rows} == expected


def test_a_harness_wire_row_has_no_core_number_and_names_its_size() -> None:
    d = _design()
    _split_harness(d)
    rows = model_derive.core_list_rows(fr.build(d).model)
    assert [(r.cable, r.core, r.colour) for r in rows] == [("-W1", None, "RD 0.5 mm²"), ("-W1", None, "BK 0.5 mm²")]


def _with_unit_document(cover: Path) -> fr.BuildResult:
    class Board(NamedTuple):
        X1: fr.Device

    @fr.unit("demo-plain-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
    def board(u: fr.Design) -> Board:
        x1 = u.device("X1", "DEMO-CONN-2P")
        fr.series(x1.x1[1], x1.x1[2], wire=(RD, 0.5))
        return Board(x1)

    d = _design()
    placed = d.add(board, "U1")
    _harness(d)
    return fr.build(d, fr.document("placed", placed, pages=CABINET_PAGES, cover=cover))


def test_a_harness_that_no_document_draws_is_a_warning(tmp_path: Path) -> None:
    cover = tmp_path / "cover.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    result = _with_unit_document(cover)
    expect_codes(result, "UNPRINTED_SET")
    (found,) = [f for f in fr.check(result) if f.code == "HARNESS_NOT_DRAWN"]
    assert found.severity.name == "WARNING"
    assert "-W1" in found.message
    assert "system document" in found.message


def _too_wide(d: fr.Design) -> None:
    plugs = _plugs(d, d.harness("W1"), 34)
    for a, b in zip(plugs[:17], plugs[17:], strict=True):
        fr.series(a.x1[1], b.x1[1], wire=(RD, 0.5))


def _interleaved(d: fr.Design) -> None:
    harness = d.harness("W1")
    p = [d.device(f"P{n}", _PLUG, parent=harness) for n in range(1, 5)]
    first, second = (d.cable(tag, "DEMO-CBL-3X0.34", length_m=1, parent=harness) for tag in ("W2", "W3"))
    first.core(1, p[0].x1[1], p[2].x1[1])
    first.core(2, p[1].x1[1], p[3].x1[1])
    second.core(1, p[0].x1[2], p[3].x1[2])
    second.core(2, p[1].x1[2], p[2].x1[2])


@pytest.mark.parametrize(
    ("design", "codes"),
    [(_too_wide, ("DOCUMENT_NO_DRAWINGS",)), (_interleaved, ("CABLE_UNPLACED", "DOCUMENT_NO_DRAWINGS"))],
    ids=["too-wide", "no-route"],
)
def test_a_block_that_cannot_be_drawn_is_named_and_says_to_split_it(
    design: Callable[[fr.Design], None], codes: tuple[str, ...], tmp_path: Path
) -> None:
    cover = tmp_path / "cover.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    d = _design()
    design(d)
    result = fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover))
    found = [f for f in fr.check(result) if f.code in codes]
    assert {f.code for f in found} == set(codes)
    for finding in found:
        assert "-W1" in finding.message, finding.message
        assert "split" in f"{finding.message} {finding.fix}"
        assert "d.harness(" in f"{finding.message} {finding.fix}"
    expect_codes(result, *(c for c in codes if c in {f.code for f in result.findings}))


def test_a_harness_longer_than_a_page_prints_every_wire_inside_the_frame(tmp_path: Path) -> None:
    cover = tmp_path / "cover.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    d = _design()
    harness = d.harness("W1")
    plugs = [d.device(f"P{n}", "DEMO-PLUG-8", parent=harness) for n in range(1, 17)]
    for a, b in zip(plugs[:8], plugs[8:], strict=True):
        for pin in range(1, 9):
            fr.series(a.x1[pin], b.x1[pin], wire=(RD, 0.5))
    pdf = written_pdf(fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover)), tmp_path)
    bottoms: dict[str, list[float]] = {}
    for page in pypdfium2.PdfDocument(pdf):
        text = page.get_textpage()
        for found in re.finditer(r"-W1-P\d+:\d", text.get_text_range()):
            bottoms.setdefault(found.group(), []).append(text.get_charbox(found.start())[1])
    assert set(bottoms) == {f"-W1-P{n}:{pin}" for n in range(1, 17) for pin in range(1, 9)}
    assert not {label: low for label, low in bottoms.items() if min(low) < _FRAME_PT}
