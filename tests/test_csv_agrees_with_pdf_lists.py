"""Each CSV of a unit's write prints what the PDF list beside it prints (model-0054 section 4).

Ruling (a), 2026-09-24: a unit's `terminals.csv`, `connectors.csv` and
`wires.csv` get the SAME document context as the unit document's PDF lists, so their end
"""

import csv
import importlib.util
import io
import runpy
import sys
from dataclasses import replace
from pathlib import Path

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from _pdf_lists import terminal_list_page
from fransys._exports import _Export, _exports
from fransys_pdf._lists import (
    document_core_rows,
    terminal_rows_for,
)
from fransys_render import bridge_pieces

from electrical_symbols import LIBRARY
from fransys_layout import DiagramLayout
from fransys_model.derive import cell_text, document_row, document_wire_rows, list_columns
from fransys_model.kernel import make_id
from fransys_model.vocab import ConductorKind, Mate
from fransys_model.vocab.tables import documents

# `--import-mode=importlib` (root pyproject.toml) never puts a test directory on `sys.path`, and
# ty cannot resolve a `sys.path` insert; `fransys_pdf`'s own hand-built model helpers are
# reused rather than copied, loaded from their file by path.
_BUILD_PATH = Path(__file__).resolve().parent.parent / "packages" / "fransys-pdf" / "tests" / "_build.py"
_build_spec = importlib.util.spec_from_file_location("_pdf_tests_build", _BUILD_PATH)
assert _build_spec is not None
assert _build_spec.loader is not None
_build = importlib.util.module_from_spec(_build_spec)
sys.modules["_pdf_tests_build"] = _build
_build_spec.loader.exec_module(_build)
_cores = runpy.run_path(str(Path(__file__).resolve().parent.parent / "packages" / "fransys" / "tests" / "test_cores_csv.py"))
bridged_terminal = _build.bridged_terminal
conductor = _build.conductor
connector = _build.connector
document = _build.document
external_port = _build.external_port
item = _build.item
location = _build.location
model = _build.model
part = _build.part
pcb_facet = _build.pcb_facet
pin = _build.pin
place = _build.place
unit = _build.unit
wire_facet = _build.wire_facet


@pytest.fixture(scope="module")
def built():
    """(model, unit id, the unit's document, strip id, board id), exports not yet written."""
    return _built(bridged=False)


def _built(*, bridged):
    """`built`'s tuple; `bridged` adds a second terminal of the strip joined to the first by a jumper."""
    c1 = location("C1", "Demo cabinet")
    ext = location("EXT", "Outside the cabinet")
    u = unit("u1", name="pump-cabinet")
    doc = document("d1", pages=CABINET_PAGES, subject=u, cover="# Cover")
    strip = item("x3", description="Strip three", unit=u.id)
    child, facet, fn, internal = bridged_terminal("t1", strip=strip.id, group="T", index=1)
    child = replace(child, unit=u.id)
    external = external_port("t1")
    b12, b12_fn, b12_port = pin("b12", "B12", unit=u.id)
    m1, m1_fn, m1_port = pin("m1", "M1", unit=u.id)
    b12_port = replace(b12_port, name="2/T1")
    m1_port = replace(m1_port, name="U1")
    w1 = replace(conductor("w1", a=internal.id, b=b12_port.id), unit=u.id)
    w2 = replace(conductor("w2", a=external.id, b=m1_port.id), unit=u.id)
    labels = (
        wire_facet("w1", subject=w1.id, label="W1"),
        wire_facet("w2", subject=w2.id, label="W2"),
    )
    board_part = part("board1", description="Invented board")
    board = item("jb1", description="Board one", part=board_part.id, unit=u.id)
    h1 = item("h1", description="Housing outside")
    h2 = item("h2", description="Housing inside")
    j1 = connector("j1", item=board.id, name="J1", markings=("1",))
    j2 = connector("j2", item=board.id, name="J2", markings=("1",))
    p1 = connector("p1", item=h1.id, name="P1", markings=("1",))
    p2 = connector("p2", item=h2.id, name="P2", markings=("1",))
    mates = tuple(Mate(id=make_id(Mate, (key,)), key=(key,), a=a[2].id, b=b[2].id) for key, a, b in (("m1", j1, p1), ("m2", j2, p2)))
    connectors = [rec for group in (j1, j2, p1, p2) for rec in (*group[:4], *group[4])]
    places = (
        place("p-strip", item=strip.id, node=c1.id),
        place("p-b12", item=b12.id, node=c1.id),
        place("p-m1", item=m1.id, node=ext.id),
        place("p-jb1", item=board.id, node=c1.id),
        place("p-h1", item=h1.id, node=ext.id),
        place("p-h2", item=h2.id, node=c1.id),
    )
    records = (c1, ext, u, strip, child, facet, fn, internal, external)
    records += (b12, b12_fn, b12_port, m1, m1_fn, m1_port, w1, w2, *labels)
    records += (board_part, board, pcb_facet("board1", subject=board_part.id), h1, h2, doc)
    if bridged:
        t2, facet2, fn2, port2 = bridged_terminal("t2", strip=strip.id, group="T", index=2)
        records += (
            replace(t2, unit=u.id),
            facet2,
            fn2,
            port2,
            replace(conductor("jmp", a=internal.id, b=port2.id, kind=ConductorKind.BRIDGE), unit=u.id),
        )
    m = model(*records, *connectors, *mates, *places)
    return m, u.id, doc, strip.id, board.id


def _read(exports, prefix):
    """The one export whose name contains `prefix` as a substring, parsed to a list of dicts."""
    (name,) = [n for n in exports if prefix in n and n.endswith(".csv")]
    return list(csv.DictReader(io.StringIO(exports[name].decode("utf-8"))))


def _unit_exports(built):
    m, unit_id, *_ = built
    return _exports(_Export(fr.pipeline._Drawn(m, {}, DiagramLayout(diagrams=(), keys=()), LIBRARY, {}), fr.settings(), unit_id))


def _all_exports(built):
    m, *_ = built
    return _exports(_Export(fr.pipeline._Drawn(m, {}, DiagramLayout(diagrams=(), keys=()), LIBRARY, {}), fr.settings()))


def _pdf_terminal_cells(built):
    """The (designation, Side A, Side B) cells the PDF terminal list of the unit document prints."""
    m, _unit_id, doc, strip, _board = built
    return [(row.designation, cell_text(row.internal_ends), cell_text(row.external_ends)) for row in terminal_rows_for(m, doc, strip)]


def test_a_units_terminal_csv_ends_equal_the_pdf_terminal_list_cell_for_cell(built):
    """Both lists, same strip: the same `side_a` and `side_b` cells, and not vacuously empty.
    Can-fail: dropping `context=` in the facade's per-strip CSV makes the inside end
    `+C1-B12:2/T1`, not the PDF's `-B12:2/T1`."""
    rows = _read(_unit_exports(built), "terminals.csv")
    csv_cells = [(row["designation"], row["side_a"], row["side_b"]) for row in rows]
    assert csv_cells == _pdf_terminal_cells(built)
    assert csv_cells == [("-X3:T:1", "-B12:2/T1", "+EXT-M1:U1")]


@pytest.mark.rule("TERMINAL-TABLE")
def test_a_bridged_terminal_prints_no_neighbour_in_a_side_in_csv_or_pdf():
    """TERMINAL-TABLE: bridge neighbours stand in `bridged_run` only; the CSV and the PDF page agree.
    Can-fail: a bridge conductor left in a side puts `-X3:T:2` into row 1's `side_a` and into the PDF twice."""
    built = _built(bridged=True)
    rows = _read(_unit_exports(built), "terminals.csv")
    assert [(r["designation"], r["side_a"], r["side_b"], r["bridged_run"]) for r in rows] == [
        ("-X3:T:1", "-B12:2/T1", "+EXT-M1:U1", "1"),
        ("-X3:T:2", "", "", "1"),
    ]
    assert terminal_list_page(built[0], built[2], bridge_pieces(LIBRARY)).count("-X3:T:2") == 1


def test_a_units_wire_label_csv_equals_the_pdf_wire_label_list_row_for_row(built):
    """A unit document has no location, so both lists use no context: full paths.
    Can-fail: passing the strip's context to the unit's `wires.csv` shortens `+C1-B12:2/T1`.
    """
    m, _unit_id, doc, _strip, _board = built
    rows = _read(_unit_exports(built), "wires")
    csv_cells = [(r["from"], r["to"], r["label"]) for r in rows]
    pdf_cells = [(r.from_, r.to, r.ends) for r in document_wire_rows(m, doc.id)]
    assert csv_cells == pdf_cells
    assert ("+EXT-M1:U1", "+C1-X3:T:1", "-M1:U1 -X3:T:1") in csv_cells  # lower designation first (OL-7, R4302; supersedes V8 terminal-first)


@pytest.mark.rule("LIST")
@pytest.mark.parametrize("designs", [pytest.param((_cores["_worked"], _cores["_paired"]), marks=pytest.mark.rule("CORE-LIST"), id="CORE-LIST")])
def test_the_cores_csv_equals_the_pdf_core_list_row_for_row(designs, tmp_path):
    """The core list prints the rows of `cores.csv`. Can-fail: a page that drops the spare branch loses its rows."""
    (tmp_path / "cover.md").write_text("# System\n", encoding="utf-8")
    for design in designs:
        result = design(tmp_path / "cover.md")
        (record,) = [
            document_row(result.model, i) for i, d in documents(result.model).items() if d.location is None and d.unit is None and d.unit_name is None
        ]
        columns = list_columns(result.model, "cores")
        page_rows = [tuple(str(getattr(r, n)) for n in columns) for r in document_core_rows(result.model, record)]
        csv_rows = [tuple(r.values()) for r in _read({p.name: p.read_bytes() for p in fr.write(result, tmp_path)}, "cores.csv")]
        assert page_rows == csv_rows
        assert any(r[-1] == "spare" for r in page_rows)
