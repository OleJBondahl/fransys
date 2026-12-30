"""Field case: a box unit nests an inner unit whose boundary pin is wired inside the box, and a top-level cable leaves it.
The bug: none found; these tests guard that the system lists fill the outside end of a boundary pin and no unit's cable is listed there.
Fixed by SYSTEM-CONTEXT S3 and model-0090/model-0191 (guards), a unit knows only below and lists its own cables."""

import csv
import io
from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from fransys.colours import BK

_TB = "DEMO-TB-2.5"
_REL: dict[str, Any] = {"revision": 1, "interface_version": 1, "date": "2026-10-16"}


class _Io(NamedTuple):
    X1: Any


@fr.unit("demo-edge-inner", text="1", by="AB", **_REL)
def _inner(d: Any) -> _Io:
    x1 = d.terminal_strip("X1", _TB, 1, interface=True)
    fr.series(x1[1].inner, d.device("M1", "DEMO-MOTOR-4KW").motor.U, wire=(BK, 2.5))
    return _Io(x1)


@fr.unit("demo-edge-box", text="1", by="AB", **_REL)
def _box(d: Any) -> _Io:
    inner = d.add(_inner, "U1")
    x9 = d.terminal_strip("X9", _TB, 1, interface=True)
    fr.series(inner.X1[1].outer, x9[1].inner, wire=(BK, 2.5))
    return _Io(x9)


class _Open(NamedTuple):
    pass


@fr.unit("demo-edge-cab", text="1", by="AB", **_REL)
def _cab(d: Any) -> _Open:
    k1 = d.device("K1", "DEMO-RLY-2CO-24")
    k2 = d.device("K2", "DEMO-RLY-2CO-24")
    cable = d.cable("W1", "DEMO-CBL-4G1.5", length_m=1)
    cable.core(1, k1.coil.A1, k2.coil.A1)
    cable.core(2, k1.coil.A2, k2.coil.A2)
    return _Open()


class _Written(NamedTuple):
    system: Path
    unit: Path


def _rows(folder: Path, pattern: str) -> list[dict[str, str]]:
    (path,) = sorted((folder / "data").glob(pattern))
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))


@pytest.fixture(scope="module")
def written(tmp_path_factory: pytest.TempPathFactory) -> _Written:
    root = tmp_path_factory.mktemp("edge")
    d = fr.design("demo_parts")
    field = d.location("F1", "Field")
    box = d.add(_box, "C1", location=None)
    motor = d.device("M9", "DEMO-MOTOR-4KW", location=field)
    d.cable("W1", "DEMO-CBL-4G1.5", location=field).core(1, box.X1[1].outer, motor.motor.U)
    (root / "inner.md").write_text("# inner\n", encoding="utf-8")
    inner = fr.document("demo-edge-inner", "demo-edge-inner", pages=CABINET_PAGES, cover=root / "inner.md")
    kind = CABINET_PAGES
    box_doc = fr.document("demo-edge-box", "demo-edge-box", pages=kind, cover=root / "inner.md")
    result = fr.build(d, inner, box_doc, fr.document("field", field, pages=kind, cover=root / "inner.md"))
    assert [f.message for f in result.findings if f.severity.name == "ERROR"] == []
    fr.write(result, root / "all", intermediates=root / "im")
    fr.write(result, root / "inner", unit="demo-edge-inner", intermediates=root / "im2")
    return _Written(root / "all", root / "inner")


def test_the_wire_list_fills_the_boundary_row(written: _Written) -> None:
    """Acceptance 4: the system wire list names the strip the boundary pin is wired to."""
    rows = _rows(written.system, "wires.csv")
    assert sorted((r["from"], r["to"]) for r in rows if "-C1-U1-X1:1" in (r["from"], r["to"]) and r["to"]) == [
        ("-C1-U1-M1:U", "-C1-U1-X1:1"),
        ("-C1-U1-X1:1", "-C1-X9:1"),
    ]


def test_the_units_wire_list_has_no_outside_row(written: _Written) -> None:
    rows = _rows(written.unit, "*-wires.csv")
    assert [(r["from"], r["to"]) for r in rows] == [("-M1:U", "-X1:1")]


def test_the_terminal_list_fills_the_outside_side(written: _Written) -> None:
    (row,) = (r for r in _rows(written.system, "*terminals.csv") if r["designation"].endswith("-C1-U1-X1:1"))
    assert (row["side_a"], row["side_b"]) == ("-C1-U1-M1:U", "-C1-X9:1")


def test_the_units_terminal_list_prints_the_outside_side_empty(written: _Written) -> None:
    (row,) = _rows(written.unit, "*-terminals.csv")
    assert (row["side_a"], row["side_b"]) == ("-M1:U", "")


def test_the_parent_strip_list_reaches_the_far_pin(written: _Written) -> None:
    """The strip above the boundary pin prints both its sides: the pin and the motor beyond."""
    (row,) = (r for r in _rows(written.system, "*terminals.csv") if "-C1-X9" in r["designation"])
    assert (row["side_a"], row["side_b"]) == ("-C1-U1-X1:1", "+F1-M9:U")


def test_the_cable_and_core_lists_fill_both_ends(written: _Written) -> None:
    (cable,) = _rows(written.system, "cables.csv")
    assert (cable["from_label"], cable["to_label"]) == ("-C1-X9", "+F1-M9")
    (core,) = _rows(written.system, "cores.csv")
    assert (core["end_a"], core["pin_a"], core["end_b"], core["pin_b"]) == ("-C1-X9", "1", "+F1-M9", "U")


def test_the_units_own_cable_and_core_lists_name_nothing_outside(written: _Written) -> None:
    assert _rows(written.unit, "*-cables.csv") == []
    assert _rows(written.unit, "*-cores.csv") == []


@pytest.fixture(scope="module")
def written_unit_cable(tmp_path_factory: pytest.TempPathFactory) -> _Written:
    root = tmp_path_factory.mktemp("unit-cable")
    d = fr.design("demo_parts")
    d.add(_cab, "C2", location=None)
    field = d.location("F1", "Field")
    k9 = d.device("K9", "DEMO-RLY-2CO-24", location=field)
    motor = d.device("M9", "DEMO-MOTOR-4KW", location=field)
    w9 = d.cable("W9", "DEMO-CBL-4G1.5", location=field)
    w9.core(1, k9.coil.A1, motor.motor.U)
    x8 = d.terminal_strip("X8", _TB, 1, location=field)
    fr.series(k9.coil.A2, x8[1].outer, wire=(BK, 2.5))
    (root / "cab.md").write_text("# cab\n", encoding="utf-8")
    cab = fr.document("demo-edge-cab", "demo-edge-cab", pages=CABINET_PAGES, cover=root / "cab.md")
    result = fr.build(d, cab, fr.document("field", field, pages=CABINET_PAGES, cover=root / "cab.md"))
    assert [f.message for f in result.findings if f.severity.name == "ERROR"] == []
    fr.write(result, root / "all", intermediates=root / "im")
    fr.write(result, root / "unit", unit="demo-edge-cab", intermediates=root / "im2")
    return _Written(root / "all", root / "unit")


def test_a_unit_owned_cable_is_in_its_units_cables_csv_not_the_system_list(
    written_unit_cable: _Written,
) -> None:
    """Decision model-0191: a cable inside a unit is in that unit's `cables.csv`, not in the system
    list, which holds the top-level cables only (the top-level `W9` is the system row)."""
    assert [r["designation"] for r in _rows(written_unit_cable.unit, "*-cables.csv")] == ["-W1"]
    assert [r["designation"] for r in _rows(written_unit_cable.system, "cables.csv")] == ["-W9"]


# TEXT_HIDES_TEXT: a falling stock of this file's builds, KI-1133 (R2647, TEXT-WIRE P0).
