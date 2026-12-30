"""Field case: a harness at the top level builds, its block is on a page, and page, core list and model agree (R6553).
It was refused outright; lifted without the page its wires were in no drawing and no list."""

import re
from collections import Counter
from typing import Any, NamedTuple, cast
lazy from collections.abc import Callable
lazy from pathlib import Path

import fransys as fr
import pypdfium2
import pytest
from _expected_codes import expect_codes
from _field_designs import written_pdf
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES
from fransys.colours import BK, RD, WH
from fransys.pipeline import _cable_room

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_cables
from fransys_model import derive as model_derive
from fransys_model.derive.cable_drawing import block_cables, block_wires, cable_block_key, drawn_blocks, drawn_open_cores
from fransys_model.derive.drawn_wires import wire_cores
from fransys_model.derive.order import port_designation_key
from fransys_model.derive.order_ladder import ladder_key
from fransys_model.kernel import render_id
from fransys_model.vocab.tables import conductors, documents, items

_PLUG = "DEMO-HSG-4F"
_FRAME_PT = 28  # 10 mm: below it a row is off the frame

type _Pairs = set[frozenset[str]]


def _design(number: str = "P-1") -> fr.Design:
    d = fr.design("demo_parts")
    d.project(title="Plant", number=number, customer="C", author="XX", revision=1)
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
    assert not {f.code for f in fr.check(result)} & {"HARNESS_WIRE_MISMATCH", "CABLE_NOT_SHOWN", "DOCUMENT_NO_TOP_LEVEL_CABLES"}

    model = result.model
    (document,) = documents(model)
    blocks = model_derive.harness_runs(model, document, model_derive.document_page_kinds(model, document))
    assert blocks is not None
    (block,) = blocks
    assert case is _bare_cable or block.line == "No part number"
    subject = next(item for item in items(model) if block.key == render_id(item))
    drawn = [(c.conductor, c.end_a, c.end_b) for cable in block_cables(model, subject, None) for c in cable.cores]
    drawn += [(w.conductor, w.end_a, w.end_b) for w in block_wires(model, subject, None)]
    assert len(drawn) == len(expected)
    assert {(c, frozenset((a, b))) for c, a, b in drawn} == {(c.id, frozenset((c.a, c.b))) for c in conductors(model).values()}

    fr.write(result, tmp_path / "out")
    (cores,) = (tmp_path / "out").rglob("*-cores.csv")
    rows = [line.split(",") for line in cores.read_text(encoding="utf-8").splitlines()[1:]]
    assert len(rows) == len(expected)
    assert {frozenset((f"{row[5]}:{row[6]}", f"{row[7]}:{row[8]}")) for row in rows} == expected


def test_a_harness_wire_row_has_no_core_number_and_names_its_size() -> None:
    d = _design()
    _split_harness(d)
    rows = model_derive.core_list_rows(fr.build(d).model)
    assert [(r.cable, r.core, r.colour) for r in rows] == [("-W1", None, "RD 0.5 mm²"), ("-W1", None, "BK 0.5 mm²")]


class _Board(NamedTuple):
    X1: fr.Device


def _with_unit_document(cover: Path) -> fr.BuildResult:
    @fr.unit("demo-plain-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
    def board(u: fr.Design) -> _Board:
        x1 = u.device("X1", "DEMO-CONN-2P")
        fr.series(x1.x1[1], x1.x1[2], wire=(RD, 0.5))
        return _Board(x1)

    d = _design()
    placed = d.add(board, "U1")
    _harness(d)
    return fr.build(d, fr.document("placed", placed, pages=CABINET_PAGES, cover=cover))


def test_a_harness_that_no_document_draws_is_a_warning(tmp_path: Path) -> None:
    cover = tmp_path / "cover.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    result = _with_unit_document(cover)
    expect_codes(result, "UNPRINTED_SET")
    (found,) = [f for f in fr.check(result) if f.code == "CABLE_NOT_SHOWN"]
    assert found.severity.name == "WARNING"
    assert "-W1" in found.message
    assert "add PageKind.CORE_LIST" in found.message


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
    [(_interleaved, ("CABLE_UNPLACED", "DOCUMENT_NO_DRAWINGS"))],
    ids=["no-route"],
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
    names, pins = set(), []
    for page in pypdfium2.PdfDocument(pdf):
        text = page.get_textpage()
        ranged = text.get_text_range()
        if "Type" not in ranged:
            continue
        names |= set(re.findall(r"-W1-P\d+", ranged))
        chars = [(text.get_text_range(i, 1), text.get_charbox(i)) for i in range(text.count_chars())]
        word = "".join(char for char, _ in chars)
        heads = [chars[found.start()][1][0] for found in re.finditer("Pin", word)]  # the two Pin columns
        pins += [(char, box[1]) for char, box in chars if char.isdigit() and any(abs(box[0] - x) < 3 for x in heads)]
    assert names == {f"-W1-P{n}" for n in range(1, 17)}
    assert Counter(char for char, _ in pins) == dict.fromkeys("12345678", 16)  # a From and a To pin per wire
    assert min(low for _, low in pins) > _FRAME_PT


def _in_unit(body: Callable[[fr.Design], object]) -> Callable[[fr.Design], object]:
    """`body` inside the unit `-U1`; returns the placed unit."""

    @fr.unit("demo-cable-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
    def board(u: fr.Design) -> _Board:
        body(u)
        return _Board(u.device("X9", "DEMO-CONN-2P"))

    return lambda d: d.add(board, "U1")


def _open_cores(d: fr.Design) -> None:
    cable, a, b = d.cable("W1", "DEMO-CBL-3X0.34", length_m=1), d.device("P1", _PLUG), d.device("P2", _PLUG)
    cable.core(1, a.x1[1], b.x1[1])
    cable.spare(2, at=a.x1[2])
    cable.spare()


def _wide_harness(d: fr.Design) -> None:
    harness, near, far = d.harness("W1"), *(d.terminal_strip(tag, "DEMO-TB-2.5", 40) for tag in ("X1", "X2"))
    cables = [d.cable(f"W{n}", "DEMO-CBL-8G0.75", length_m=1, parent=harness) for n in range(2, 7)]
    for n in range(40):
        cables[n // 8].core(n % 8 + 1, near[n + 1], far[n + 1])


def _built(case: Callable[[fr.Design], object], cover: Path, number: str, *, in_unit: bool) -> fr.BuildResult:
    d = _design(number)
    placed = case(d)
    units = [fr.document("placed", placed, pages=SYSTEM_PAGES, cover=cover)] if in_unit else []
    return fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover), *units)


def _rows(ends: tuple[Any, ...], *, top: bool) -> list[list[Any]]:
    """The end boxes of one side, one list per part (a part's ends share a height), each left to right."""
    found = [e for e in ends if e.top is top]
    return [sorted((e for e in found if e.y == y), key=lambda e: e.x) for y in sorted({e.y for e in found})]


def _assert_drawn_in_order(model, unit, subject, block) -> None:
    """The unit end stands on top in core order; a far end follows the top pins, then its free pins in pin order."""
    cables = block_cables(model, subject, unit)
    rank: dict[object, tuple[object, ...]] = {c.conductor: (place, c.index) for place, cable in enumerate(cables) for c in cable.cores}
    rank |= {o.core: (o.place, o.index) for o in drawn_open_cores(model, cables)}
    for wire in wire_cores(model, subject, unit):
        keys = [port_designation_key(model, p, unit=unit) for p in (wire.end_a, wire.end_b)]
        rank[wire.conductor] = (len(cables), (*keys, wire.index))
    top_x = {m.core: m.x for end in block.ends if end.top for cell in end.cells for m in cell.landings}

    def key(cell, *, top: bool) -> tuple[Any, ...]:  # a top cell follows nothing, so it runs by its lowest core
        places = [] if top else [top_x[m.core] for m in cell.landings if m.core in top_x]
        return (not places, min(places, default=0), min(rank[m.core] for m in cell.landings))

    for top in (True, False):
        for row in _rows(block.ends, top=top):
            firsts = []
            for end in row:
                cells = sorted(end.cells, key=lambda c: c.x)
                landed = [key(c, top=top) for c in cells if c.landed]
                free = [ladder_key(model, c.port) for c in cells if not c.landed]
                assert [c.landed for c in cells] == [True] * len(landed) + [False] * len(free), f"{end.label}: free pin first"
                assert (landed, free) == (sorted(landed), sorted(free)), f"{end.label}: pins out of order"
                firsts.append(landed[0])
            assert firsts == sorted(firsts), "the ends of a row are out of order"


@pytest.mark.rule("VIEW")
@pytest.mark.parametrize(
    ("case", "in_unit"),
    [  # each member of `drawn_blocks`; True: placed as a unit with its own document
        pytest.param(_bare_cable, False, marks=pytest.mark.rule("CABLE-DRAWING"), id="CABLE-DRAWING"),
        *(pytest.param(case, False, id=case.__name__[1:]) for case in _CASES[1:]),
        pytest.param(_in_unit(_harness), True, id="unit-harness"),
        pytest.param(_in_unit(_bare_cable), True, id="unit-bare-cable"),
        pytest.param(_open_cores, False, id="open-cores"),
        pytest.param(_wide_harness, False, id="wide-block"),
    ],
)
def test_every_block_is_on_a_page_in_order_or_an_error(
    case: Callable[[fr.Design], object], *, in_unit: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (cover := tmp_path / "cover.md").write_text("# Cover\n", encoding="utf-8")
    result = _built(case, cover, "P-1", in_unit=in_unit)
    model = result.model
    assert not {f.code for f in fr.check(result)} & {"CABLE_NOT_SHOWN", "CABLE_UNPLACED", "DOCUMENT_NO_DRAWINGS"}
    laid = lay_out_cables(model, LIBRARY, _cable_room(model, cast("Any", result.settings.pdf)))[0].blocks

    found = []
    for document in documents(model):
        kinds = model_derive.document_page_kinds(model, document)
        paged = {b.key for b in model_derive.harness_runs(model, document, kinds) or ()}
        refs = {ref.key for ref in model_derive.cable_blocks(model, document, model_derive.harness_cables_for(model, document, kinds))}
        assert refs <= paged & laid.keys(), "a block is on no page or not drawn"
        found += refs
    assert len(found) == 1, "each design has one block in one document's reading"
    ((unit, subject),) = [pair for pair in drawn_blocks(model) if cable_block_key(*pair) == found[0]]
    block = laid[found[0]]
    _assert_drawn_in_order(model, unit, subject, block)

    parts = _rows(block.ends, top=True)
    assert (len(parts) > 1) is (case is _wide_harness)
    for one in parts + _rows(block.ends, top=False):
        assert {e.label for e in one} == {e.label for e in block.ends if e.top is one[0].top}, "a part drops an end tag"
    if len(parts) > 1:
        named_parts = [f for f in block.frames if any(f.y <= b.box.y < f.y + f.h and b.heading for b in block.boxes)]
        assert (bool(block.harness_label), len(named_parts)) == (True, len(parts)), "a part has no harness box, name or cable name"

    for number, target, broken_value, code in (  # its own project number: the facade keeps the last model's drawing
        ("P-2", "fransys_layout.engines.cable.engine.place_block", lambda _facts: None, "CABLE_UNPLACED"),
        ("P-3", "fransys_pdf._cable_checks.content_extent", lambda *_: 0, "DOCUMENT_NO_DRAWINGS"),
    ):
        with monkeypatch.context() as broken:
            broken.setattr(target, broken_value)
            refused = _built(case, cover, number, in_unit=in_unit)
            named = [f for f in fr.check(refused) if f.code == code and f.severity.name == "ERROR" and "W1" in f.message]
            assert named, f"no {code} for the block that has no page"
            expect_codes(refused, *([code] if code in {f.code for f in refused.findings} else []))
