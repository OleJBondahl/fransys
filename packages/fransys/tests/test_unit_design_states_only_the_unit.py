"""UNIT-DESIGN-TRUTH (designer R5581): a unit design set and a unit release state only the unit.

A unit placed twice has no placement that holds for both: `fr.release` by name refuses, and the
design set of `fr.write` equals the unit built alone, with no cell naming a thing outside it.
"""

import csv
import io
from typing import NamedTuple

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES

from fransys_model import derive

_NAME = "demo-lamp-box"


class _Io(NamedTuple):
    x1: fr.TerminalStrip
    a1: fr.Device


@fr.unit(_NAME, revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _box(u):
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5", 3, interface=(1, 2))
    h1 = u.device("H1", "DEMO-LAMP-24")
    fr.series(x1[1], h1.lamp, x1[2], wire=("BK", 0.5))
    return _Io(x1, u.device("A1", "DEMO-PLC-DO-2", interface=True))


def _build(tmp_path, count):
    cover = tmp_path / "cab.md"
    cover.write_text("# Cab\n", encoding="utf-8")
    d = fr.design("demo_parts")
    if count == 0:  # the unit alone: one placement, its document named by the release
        d.add(_box, "U1", location=d.location("C1", "Cabinet 1"))
        return fr.build(d, fr.document(_NAME, _NAME, pages=CABINET_PAGES, cover=cover))
    d.project(title="Demo", number="P-1", customer="X", revision=1, author="AB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    fld = d.location("FLD", "Field")
    docs = []
    for i in range(1, count + 1):
        placed = d.add(_box, f"U{i}", location=d.location(f"C{i}", f"Cabinet {i}"))
        switch = d.device(f"S{i}", "DEMO-SWITCH-2P", location=fld)
        cable = d.cable(f"W{i}", "DEMO-CBL-4G1.5")
        cable.core(1, switch.x1[1], placed.x1[1])
        cable.core(2, switch.x1[2], placed.x1[2])
        relay = d.device(f"K{i}", "DEMO-RLY-2CO-24", location=fld)
        cable.core(3, placed.a1.do_1[1], relay.coil.A1)
        cable.core(4, relay.coil.A2, placed.x1[2])
        d.unused(placed.a1.do_2)
        relay.coil.plc(fr.DO, f"RUN{i}", description=f"d{i}")
        docs.append(fr.document(f"U{i}", placed, pages=CABINET_PAGES, cover=cover))
    return fr.build(d, *docs, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover))


@pytest.fixture(scope="module")
def twice(tmp_path_factory):
    return _build(tmp_path_factory.mktemp("twice"), 2)


@pytest.fixture(scope="module")
def alone(tmp_path_factory):
    return _build(tmp_path_factory.mktemp("alone"), 0)


def _files(root):
    return {path.name: path.read_bytes() for path in root.rglob("*") if path.is_file() and path.suffix == ".csv"}


# Left out of the comparison: the placement column.
_UNCOMPARED = {"-designations.csv": "reference"}


def _split(data, name):
    """The rows without the uncompared column of list `name`, and that column's cells."""
    rows = list(csv.reader(io.StringIO(data.decode("utf-8"))))
    end = next((end for end in _UNCOMPARED if name.endswith(end)), None)
    if end is None:
        return rows, set()
    at = rows[0].index(_UNCOMPARED[end])
    return [row[:at] + row[at + 1 :] for row in rows], {row[at] for row in rows[1:]}


def test_release_by_name_of_a_unit_placed_twice_is_refused_and_writes_nothing(twice, tmp_path):
    with pytest.raises(fr.FransysError, match=r"2 units are instances of .demo-lamp-box.:.*Build the unit alone"):
        fr.release(twice, tmp_path / "rel", unit=_NAME)
    assert not (tmp_path / "rel").exists()


def test_export_names_by_name_agree_with_the_files_write_makes(twice, tmp_path):
    names = fr.export_names(twice, unit=_NAME)
    assert not {kind for kind, _subject in names if kind in {"pdf", "ring_out"}}
    paths = fr.write(twice, tmp_path / "out", unit=_NAME)
    assert paths == tuple(sorted(tmp_path / "out" / name for name in names.values()))


@pytest.mark.rule("VIEW")
@pytest.mark.parametrize("outside", [pytest.param(b"FLD", marks=pytest.mark.rule("UNIT-DESIGN-SET"), id="UNIT-DESIGN-SET")])
def test_the_design_set_equals_the_unit_alone_except_the_placement_column(twice, alone, tmp_path, outside):
    fr.write(twice, tmp_path / "twice")
    fr.write(alone, tmp_path / "alone", unit=None)
    got = _files(tmp_path / "twice" / "units" / _NAME)
    want = _files(tmp_path / "alone" / "units" / _NAME)
    assert got.keys() == want.keys()
    for name, data in got.items():
        assert _split(data, name)[0] == _split(want[name], name)[0], name
    assert _split(got["demo-lamp-box-v1.1-designations.csv"], "-designations.csv")[1] == {""}, "a design set states no placement"
    assert not [name for name, data in got.items() if b"RUN" in data], "a placement's request name is not the unit's"
    assert not [name for name, data in got.items() if outside in data]


def test_a_design_sets_plc_rows_name_no_field_device_outside_the_unit(twice):
    for unit in derive.units(twice.model):
        rows = derive.plc_channel_rows(twice.model, unit=unit, design=True)
        assert {(row.field_device_designation, row.wired_to or "") for row in rows} == {(None, "")}
