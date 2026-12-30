"""`[export]`: which reports are written, how files are named, placed and encoded (SO-C part B)."""

import io
import itertools
import json
import xml.etree.ElementTree as ET
import zipfile
from tempfile import TemporaryDirectory
from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _factory import folded
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES, unit_document
from fransys.colours import BK

from fransys_model.derive import cable_list_rows, cable_rows, document_rows, document_unit, net_list_rows, terminal_rows, wire_rows

from ._settings_text_builds import consumer_file, skid_result

pytestmark = pytest.mark.wp("facade")

_REPORT_STEMS = ("bom", "plc", "wires", "designations", "cables", "cores")


def _written(tmp_path: Path, text: str | None) -> dict[str, bytes]:
    """Every file of the system set `fr.write` makes for the skid under the settings `text`, by relative path (not `units/`, R3596)."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = None if text is None else consumer_file(tmp_path, text)
    out = tmp_path / "out"
    fr.write(skid_result(path), out)
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file() and "units" not in p.relative_to(out).parts}


def _csv_names(files: dict[str, bytes]) -> list[str]:
    return [name for name in files if name.endswith(".csv")]


def test_the_default_form_writes_the_six_reports_under_data(tmp_path: Path) -> None:
    files = _written(tmp_path, None)
    stems = {name.split("-")[-1].removesuffix(".csv") for name in _csv_names(files)}
    assert set(_REPORT_STEMS) <= stems
    assert all(name.startswith("data/") for name in _csv_names(files))
    assert all(not name.startswith("data/") for name in files if name.endswith(".pdf"))


def test_a_reports_subset_writes_the_listed_reports_only(tmp_path: Path) -> None:
    files = _written(tmp_path, '[export]\nreports = ["bom", "cores"]\n')
    stems = {name.split("-")[-1].removesuffix(".csv") for name in _csv_names(files)}
    assert not {"plc", "wires", "designations", "cables"} & stems
    assert {"bom", "cores"} <= stems


@pytest.mark.rule("LIST")
@pytest.mark.parametrize("kind", [pytest.param("nope", id="EXPORT-OPTION-CHECKS")])
def test_a_report_kind_that_is_not_one_is_refused_naming_the_kinds(tmp_path: Path, kind) -> None:
    path = consumer_file(tmp_path, f'[export]\nreports = ["bom", "{kind}"]\n')
    with pytest.raises(fr.SettingsError, match=rf'"reports" is \'{kind}\'; known: bom, plc, wires'):
        skid_result(path)


def test_the_name_signs_are_the_consumers(tmp_path: Path) -> None:
    text = '[export]\nname_join = "_"\nversion_sign = "_r"\n'
    names = set(_written(tmp_path, text))
    assert "data/P-1_r1.1_bom.csv" in names
    assert "data/P-1_r1.1_terminals.csv" in names
    assert "demo-skid.pdf" in names


def test_a_ref_sign_that_folds_a_name_sign_refuses_the_names_that_hold_it(tmp_path: Path) -> None:
    """`~` folds `-`: the skid's project number `P-1` and release name `demo-skid` hold it, so the build refuses (EXPORT-NAMES R2771)."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    result = skid_result(consumer_file(tmp_path, '[export]\nref_sign = "~"\n'))
    expect_codes(result, "EXPORT_NAME_CHARACTER")
    with pytest.raises(fr.BuildFailedError, match="EXPORT_NAME_CHARACTER") as raised:
        fr.write(result, tmp_path / "out")
    assert "project number 'P-1'" in str(raised.value)


def test_the_refused_name_finding_names_ref_sign_and_proposes_no_name_holding_the_refused_sign(tmp_path: Path) -> None:
    tmp_path.mkdir(parents=True, exist_ok=True)
    result = skid_result(consumer_file(tmp_path, '[export]\nref_sign = "~"\n'))
    expect_codes(result, "EXPORT_NAME_CHARACTER")
    (found,) = [f for f in result.findings if f.code == "EXPORT_NAME_CHARACTER" and "project number" in f.message]
    assert '[export] ref_sign = "-"' in found.message
    assert "P-1001" not in found.message


def test_the_default_signs_name_the_files_as_before(tmp_path: Path) -> None:
    names = set(_written(tmp_path, None))
    assert "data/P-1-v1.1-bom.csv" in names
    assert "data/P-1-v1.1-terminals.csv" in names


def test_the_data_folder_is_the_consumers(tmp_path: Path) -> None:
    files = _written(tmp_path, '[export]\ndata_dir = "tables"\n')
    assert "tables/P-1-v1.1-bom.csv" in files
    assert not any(name.startswith("data/") for name in files)


def test_a_file_outside_the_data_suffixes_stays_on_top(tmp_path: Path) -> None:
    files = _written(tmp_path, '[export]\ndata_suffixes = [".xml"]\n')
    assert "P-1-v1.1-bom.csv" in files
    assert not any(name.startswith("data/") for name in files)


def test_the_csv_form_is_the_consumers_in_every_csv(tmp_path: Path) -> None:
    ours = _written(tmp_path / "a", None)
    text = '[export]\ncsv_delimiter = ";"\ncsv_encoding = "utf-8-sig"\ncsv_newline = "\\r\\n"\n'
    theirs = _written(tmp_path / "b", text)
    name = "data/P-1-v1.1-bom.csv"
    assert theirs[name] != ours[name]
    assert theirs[name].startswith(b"\xef\xbb\xbf")
    assert not ours[name].startswith(b"\xef\xbb\xbf")
    first = theirs[name].decode("utf-8-sig").split("\r\n")[0]
    assert ";" in first
    assert "," not in first
    assert all(theirs[n].startswith(b"\xef\xbb\xbf") for n in _csv_names(theirs))


def test_only_a_csv_takes_the_csv_encoding(tmp_path: Path) -> None:
    files = _written(tmp_path, '[export]\ncsv_encoding = "utf-8-sig"\n')
    for name, data in files.items():
        if not name.endswith(".csv"):
            assert not data.startswith(b"\xef\xbb\xbf"), name


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ('csv_quoting = "sometimes"', r'"csv_quoting" is \'sometimes\'; known: minimal, all'),
        ('csv_delimiter = ";;"', r'"csv_delimiter" is \';;\': use one character'),
        ('csv_encoding = "klingon"', r'"csv_encoding" is \'klingon\': not a Python codec'),
    ],
)
def test_an_unusable_csv_setting_is_refused_at_build(tmp_path: Path, line: str, message: str) -> None:
    path = consumer_file(tmp_path, f"[export]\n{line}\n")
    with pytest.raises(fr.SettingsError, match=message):
        skid_result(path)


def test_csv_quoting_all_quotes_every_cell(tmp_path: Path) -> None:
    files = _written(tmp_path, '[export]\ncsv_quoting = "all"\n')
    bom = next(data for name, data in files.items() if name.endswith("bom.csv"))
    assert bom.decode("utf-8").splitlines()[0].startswith('"')


_RING = '[export]\nreports = ["ring_out"]\n'
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _sheet_rows(data: bytes) -> list[list[str]]:
    """The cell texts of the first sheet of an `.xlsx`, row by row, read from its zip and XML."""
    with zipfile.ZipFile(io.BytesIO(data)) as book:
        strings = ET.fromstring(book.read("xl/sharedStrings.xml"))  # noqa: S314 -- our own output
        shared = ["".join(t.text or "" for t in si.iter(f"{_NS}t")) for si in strings.iter(f"{_NS}si")]
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))  # noqa: S314 -- our own output
    rows = []
    for row in sheet.iter(f"{_NS}row"):
        cells = {}
        for cell in row.iter(f"{_NS}c"):
            value = cell.find(f"{_NS}v")
            if value is not None and value.text is not None:
                text = value.text
                cells[cell.get("r", "")] = shared[int(text)] if cell.get("t") == "s" else text
        width = 11
        rows.append([cells.get(f"{chr(65 + i)}{row.get('r')}", "") for i in range(width)])
    return rows


def _ring_files(tmp_path: Path, text: str = _RING) -> dict[str, bytes]:
    return {name: data for name, data in _written(tmp_path, text).items() if name.endswith(".xlsx")}


def test_ring_out_is_off_by_default(tmp_path: Path) -> None:
    assert not _ring_files(tmp_path, '[export]\nreports = ["bom"]\n')
    assert not [name for name in _written(tmp_path / "d", None) if name.endswith(".xlsx")]


def test_ring_out_writes_one_sheet_per_pdf_with_its_stem(tmp_path: Path) -> None:
    files = _written(tmp_path, _RING)
    pdfs = {name.removesuffix(".pdf") for name in files if name.endswith(".pdf")}
    assert pdfs
    assert {name.removesuffix(".xlsx") for name in files if name.endswith(".xlsx")} == pdfs


def test_ring_out_bytes_are_the_same_in_two_writes(tmp_path: Path) -> None:
    assert _ring_files(tmp_path / "a") == _ring_files(tmp_path / "b")


class _NoInterface(NamedTuple):
    """The interface of the ring-out unit: nothing is reached from outside."""


@fr.unit("ring-cab", revision=1, interface_version=1, date="2026-10-15", text="First issue", by="OJB", title="Ring", number="R-1")
def _ring_cab(d: fr.Design) -> _NoInterface:
    """A wire, a cable core to a motor and a bridged strip: one join of each kind."""
    strip = d.terminal_strip("X1", "DEMO-TB-2.5")
    d.terminal_strip("X2", "DEMO-TB-2.5", 4).run("P", 4, bridged=True)
    fr.series(strip[1], d.cable("W1", "DEMO-CBL-8G0.75"), d.device("M1", "DEMO-MOTOR-4KW").motor.U, wire=(BK, 2.5))
    fr.series(strip[2], strip[3], wire=(BK, 2.5))
    return _NoInterface()


class _Io(NamedTuple):
    """The boundary of the ring-io unit: two terminals the ship wires reach."""

    x3: fr.TerminalStrip


@fr.unit("ring-io", revision=1, interface_version=1, date="2026-10-15", text="First issue", by="OJB", title="Io", number="R-2")
def _ring_io(d: fr.Design) -> _Io:
    """A strip with two boundary terminals and nothing inside."""
    return _Io(d.terminal_strip("X3", "DEMO-TB-2.5", 2, interface=(1, 2)))


@folded
def _ring_cab_result(*, ship: bool = False, text: str = _RING) -> fr.BuildResult:
    """The ring-out cabinet built once per process for each ship flag and settings text."""
    with TemporaryDirectory() as folder:
        return _build_ring_cab(Path(folder), ship=ship, text=text)


def _build_ring_cab(tmp_path: Path, *, ship: bool, text: str) -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Ring", number="R-1", customer="Co", revision=1, author="OJB")
    d.revision(1, date="2026-10-15", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    d.add(_ring_cab, "U1")
    cover = tmp_path / "cover.md"
    cover.write_text("# Ring\n", encoding="utf-8")
    documents = [fr.document("ring-cab", "ring-cab", pages=CABINET_PAGES, cover=cover)]
    if ship:
        io = d.add(_ring_io, "U2")
        fr.series(io.x3[1], d.cable("W9", "DEMO-CBL-8G0.75"), d.device("M2", "DEMO-MOTOR-4KW").motor.U)
        fr.series(io.x3[2], d.device("M3", "DEMO-MOTOR-4KW").motor.U, wire=(BK, 2.5))
        documents.append(fr.document("cab", cab, pages=CABINET_PAGES, cover=cover))
        documents.append(fr.document("ring-io", "ring-io", pages=CABINET_PAGES, cover=cover))
        documents.append(fr.document("system", None, pages=SYSTEM_PAGES, cover=cover))
    return fr.build(d, *documents, settings=fr.settings(consumer_file(tmp_path, text)))


def test_every_join_of_the_model_is_one_row_of_the_sheet(tmp_path: Path) -> None:
    result = _ring_cab_result()
    model = result.model
    (record,) = document_rows(model)
    unit = document_unit(model, record.id)
    expected = [("Wire", w.from_, w.to) for w in wire_rows(model, unit=unit, context=record.location)]
    expected += [
        ("Core", c.end_a_designation, c.end_b_designation) for u in cable_list_rows(model, unit=unit) for c in cable_rows(model, u.cable, unit=unit)
    ]
    groups: dict[int, list[str]] = {}
    for t in terminal_rows(model, unit=unit, context=record.location):
        if t.bridged_run is not None:
            groups.setdefault(t.bridged_run, []).append(t.designation)
    expected += [("Bridge", a, b) for g in groups.values() for a, b in itertools.pairwise(g)]
    fr.write(result, tmp_path / "out")
    (path,) = (tmp_path / "out").glob("*.xlsx")
    lines = [r for r in _sheet_rows(path.read_bytes()) if len(r) > 3 and r[0].isdigit()]
    assert sorted((r[1], r[2], r[3]) for r in lines) == sorted(expected)
    assert {kind for kind, _, _ in expected} == {"Wire", "Core", "Bridge"}
    assert all(r[7].startswith("p") for r in lines if r[1] in {"Wire", "Core"})
    assert all(r[7] == "" for r in lines if r[1] == "Bridge")
    cores = [r[6] for r in lines if r[1] == "Core"]
    assert len(cores) == sum(1 for kind, _, _ in expected if kind == "Core")
    assert set(cores) == {"0.75"}


def test_a_ring_out_word_is_the_consumers(tmp_path: Path) -> None:
    (ours,) = _ring_files(tmp_path / "a").values()
    (theirs,) = _ring_files(tmp_path / "b", _RING + '[words]\nring_status = "State"\n').values()
    assert "Status" in _sheet_rows(ours)[1]
    assert "State" in _sheet_rows(theirs)[1]
    assert "Status" not in _sheet_rows(theirs)[1]


def _ship_sheet(tmp_path: Path, text: str = _RING) -> tuple[fr.BuildResult, dict[str, list[list[str]]]]:
    result = _ring_cab_result(ship=True, text=text)
    fr.write(result, tmp_path / "out")
    sheets = {p.stem: [r for r in _sheet_rows(p.read_bytes()) if r[0].isdigit()] for p in (tmp_path / "out").glob("*.xlsx")}
    return result, sheets


def test_a_ship_level_sheet_lists_its_drawn_joins_and_no_unit_join(tmp_path: Path) -> None:
    result, sheets = _ship_sheet(tmp_path)
    model = result.model
    top = {c.end_a_designation for u in cable_list_rows(model) for c in cable_rows(model, u.cable)}
    assert top
    ship = sheets["cab"]
    assert {r[2] for r in ship if r[1] == "Core"} == top
    (wire,) = (r for r in ship if r[1] == "Wire")  # the ship-to-unit wire is drawn on the ship page
    assert "-M3" in wire[2] + wire[3]
    assert not [r for r in ship if any(tag in r[2] + r[3] for tag in ("X1", "X2", "M1"))]  # no join inside the ring-cab unit
    assert not [r for r in ship if r[1] == "Bridge"]
    ship_doc = next(r.id for r in document_rows(model) if r.location is not None)
    assert ("ring_out", ship_doc) in fr.export_names(result)


def test_a_wire_with_both_ends_in_the_units_own_strip_is_a_row_of_its_sheet(tmp_path: Path) -> None:
    fr.write(_ring_cab_result(), tmp_path / "out")
    (path,) = (tmp_path / "out").glob("*.xlsx")
    wires = [r for r in _sheet_rows(path.read_bytes()) if r[0].isdigit() and r[1] == "Wire"]
    assert wires == [["1", "Wire", "-X1:2", "-X1:3", "-X1:2 -X1:3", "BK", "2.5", "p2:6A", "", "", ""]]


class _Pins(NamedTuple):
    x: fr.Device


@fr.unit("lr-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _board(u: fr.Design) -> _Pins:
    return _Pins(u.device("J1", "DEMO-HSG-4M", interface=True))


def test_the_listing_report_writes_each_set_and_needs_a_project(tmp_path: Path) -> None:
    house = fr.settings(consumer_file(tmp_path, '[export]\nreports = ["listing"]\n'))
    d = fr.design("demo_parts")
    d.project(title="Listing", number="LR-1", customer="Example Co", revision=1, author="AB")
    d.revision(1, date="2026-10-14", text="First issue", created="AB")
    plug, strip = d.device("X1", "DEMO-HSG-4F"), d.terminal_strip("X2", "DEMO-TB-2.5", 4, bridged=(1, 2))
    fr.mate(plug, (board := d.add(_board, "A1")).x)
    fr.series(plug.x1[1], strip[1], wire=(BK, 0.5))
    fr.series(strip[2], d.cable("W1", "DEMO-CBL-8G0.75"), d.device("M1", "DEMO-MOTOR-4KW").motor.U, wire=(BK, 0.75))
    fr.series(plug.x1[2], strip[3], wire=fr.BUSBAR)
    fr.earth(d.device("M2", "DEMO-MOTOR-4KW").motor.PE)
    result = fr.build(d, unit_document(board), fr.document("system", None, pages=(fr.PageKind.SCHEMATIC,)), settings=house)
    folder = fr.release(result, tmp_path / "rel", unit="lr-board")
    assert (folder / "data" / "lr-board-v1.1-listing.json").read_bytes() == (folder / "baseline" / "listing.json").read_bytes()
    fr.write(result, tmp_path / "out")
    listing = json.loads((tmp_path / "out" / "data" / "LR-1-v1.1-listing.json").read_text(encoding="utf-8"))
    assert {row["kind"] for row in listing["conductors"]} >= {"wire", "core", "bridge", "busbar"}
    assert all(row["a"] and row["b"] for row in (*listing["conductors"], *listing["mates"]))
    assert listing["mates"]
    assert any(port.endswith("-M2:PE") for net in listing["nets"] for port in net["ports"])
    with pytest.raises(fr.FransysError, match=r"d\.project"):
        fr.write(fr.build(fr.design("demo_parts"), settings=house), tmp_path / "bare")


@pytest.mark.rule("LIST-NETS")
def test_the_nets_list_joins_a_unit_pins_by_what_stands_in_it(tmp_path: Path) -> None:
    house = fr.settings(consumer_file(tmp_path, '[export]\nreports = ["nets"]\n'))
    d = fr.design("demo_parts")
    d.project(title="Nets", number="NE-1", customer="Example Co", revision=1, author="AB")
    d.revision(1, date="2026-10-14", text="First issue", created="AB")
    plug = d.device("X1", "DEMO-HSG-4F")
    fr.mate(plug, (board := d.add(_board, "A1")).x)
    fr.series(plug.x1[2], plug.x1[3], wire=(BK, 0.5))
    fr.series(board.x.x1[1], board.x.x1[4], wire=(BK, 0.5))  # the parent's wire and name: no part of the unit
    d.dc_supply("P3", plus=board.x.x1[1], minus=d.terminal_strip("X4", "DEMO-TB-2.5", 1)[1], voltage=24, names=("PAR", "0V-C"))
    d.terminal_strip("X3", "DEMO-TB-FUSE-2.5", 1)
    meter = d.device("B1", "DEMO-TX-3W-2V")
    d.dc_supply("P1", plus=meter.power[1], minus=meter.power[3], voltage=24, names=("Z", "0V"))
    d.dc_supply("P2", plus=meter.feed[2], minus=meter.power[4], voltage=24, names=("A", "0V-B"))
    d.device("K1", "DEMO-RELAY-MOD-2")
    result = fr.build(d, unit_document(board), fr.document("system", None, pages=(fr.PageKind.SCHEMATIC,)), settings=house)
    fr.write(result, tmp_path / "out")
    design, unit = (next(tmp_path.glob(f"out/{at}data/*-nets.csv")).read_text(encoding="utf-8-sig") for at in ("", "units/*/"))
    rows = [line.split(",") for line in design.splitlines()[1:]]
    net_of = {(designation, pin): (net, name) for net, name, designation, pin in rows}
    assert net_of["-A1-J1:2", "2"][0] == net_of["-A1-J1:3", "3"][0] == net_of["-X1:2", "2"][0]
    assert net_of["-B1:1", "1"] == net_of["-B1:2", "2"]
    assert net_of["-A1-J1:1", "1"] == net_of["-A1-J1:4", "4"]
    assert net_of["-A1-J1:1", "1"][1] == "PAR"
    assert net_of["-B1:1", "1"][1] == "A; Z"
    assert len({net for net, _, designation, _ in rows if designation == "-X3:1"}) == 2
    held = [line.split(",") for line in unit.splitlines()[1:]]
    assert [tuple(row[:3]) for row in held] == [(str(n), "", f"-J1:{n}") for n in range(1, 5)]
    for model in (result.model, skid_result().model):
        found = net_list_rows(model)
        assert len({(row.designation, row.pin) for row in found}) == len(found) > 0
