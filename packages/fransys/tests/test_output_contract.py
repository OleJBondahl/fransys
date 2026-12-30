"""Each output prints a fact in the same text as every other output that prints it (CROSS-OUTPUT-CONTRACT, R4425).

One model is written whole and as unit `contract-cab`. The expected text is read from the files the write produces and
compared pairwise; the model is not asked, so a printer that drifts from the others fails whichever it is.
"""

import csv
import html
import io
import re
from typing import TYPE_CHECKING

import fransys as fr
import pytest
from _factory import built
from board_cab import Open
from fransys.colours import BU

from fransys_model.derive import CELL_SEPARATOR

if TYPE_CHECKING:
    from pathlib import Path


@fr.unit("contract-cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _cab(u: fr.Design) -> Open:
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5", 2)
    k1, k2 = u.device("K1", "DEMO-RLY-2CO-24"), u.device("K2", "DEMO-RLY-2CO-24")
    w1 = u.cable("W1", "DEMO-CBL-4G1.5", length_m=1)
    w1.core(1, k1.coil.A1, k2.coil.A1)
    w1.core(2, k1.coil.A2, k2.coil.A2)
    rack = u.rack("R1")
    card = u.device("KE1", "DEMO-PLC-DO-2", parent=rack, position=1)
    fr.series(card.do_1[1], x1[1], wire=(BU, 0.5))
    fan = u.device("K3", "DEMO-RLY-2CO-24")
    fr.series(card.do_2[2], fan.coil.A1, wire=(BU, 0.5))
    fr.series(fan.coil.A2, x1[2], wire=(BU, 0.5))
    fan.coil.plc(fr.DO, "Fan")
    card.do_1.plc(name="idle")
    mixed = u.device("KE2", "DEMO-PLC-DIO-MIXED", parent=rack, position=2)
    for channel, name in ((mixed.di_1, "unused"), (mixed.di_2, "reserve"), (mixed.do_1, "free"), (mixed.do_2, "spare_o"), (mixed.di_10, "wide")):
        channel.plc(name=name)
    return Open()


def _built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    ext = d.location("EXT", "External")
    cab = d.location("CAB", "Cabinet")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    h1 = d.device("H1", "DEMO-LAMP-24", location=ext, description="Pump lamp")
    w9 = d.cable("W9", "DEMO-CBL-4G1.5", length_m=5)
    w9.core(1, x1[1], h1.lamp[1])
    w9.core(2, x1[2], h1.lamp[2])
    d.add(_cab, "U1", location=cab)
    return built(d)


def _file(paths: tuple[Path, ...], unit: str | None, suffix: str) -> Path:
    (path,) = (p for p in paths if p.name.endswith(suffix) and (unit is not None or not p.name.startswith("contract-cab-")))
    return path


def _rows(paths: tuple[Path, ...], unit: str | None, suffix: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(_file(paths, unit, suffix).read_text(encoding="utf-8"))))


def _xml(paths: tuple[Path, ...], unit: str | None, attribute: str, tag: str) -> list[str]:
    text = _file(paths, unit, ".xml").read_text(encoding="utf-8")
    return [html.unescape(m) for m in re.findall(rf'<{tag} [^>]*\b{attribute}="([^"]*)"', text)]


def _written(tmp: Path, unit: str | None) -> tuple[Path, ...]:
    return tuple(fr.write(_built(), tmp / (unit or "system"), unit=unit))


@pytest.fixture(scope="module", params=[None, "contract-cab"])
def written(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> tuple[str | None, tuple[Path, ...]]:
    unit = request.param
    assert unit is None or isinstance(unit, str)
    return unit, _written(tmp_path_factory.mktemp("contract"), unit)


type Written = tuple[str | None, tuple[Path, ...]]


def _core_end(row: dict[str, str], side: str) -> str:
    """A cores.csv end as the other lists print a pin: `device:pin`."""
    return ":".join(filter(None, (row[f"end_{side}"], row[f"pin_{side}"])))


def _parts(cells: list[str]) -> set[str]:
    return {part for cell in cells for part in cell.split(CELL_SEPARATOR) if part}


def test_every_output_prints_a_designation_the_designations_list_prints(written: Written) -> None:
    unit, paths = written
    listed = {r["designation"] for r in _rows(paths, unit, "designations.csv")}
    cables = {r["designation"] for r in _rows(paths, unit, "cables.csv")}
    assert cables == {r["cable"] for r in _rows(paths, unit, "cores.csv")}
    printed = {
        "cables": cables,
        "bom": _parts([r["designations"] for r in _rows(paths, unit, "bom.csv")]),
        "plc": {r["pin"].rsplit(":", 1)[0] for r in _rows(paths, unit, "plc.csv")},
        "terminals": {r["designation"] for r in _rows(paths, unit, "terminals.csv")},
    }
    for output, designations in printed.items():
        assert designations, output
        assert designations <= listed, output


def test_every_output_prints_the_description_the_designations_list_prints(written: Written) -> None:
    unit, paths = written
    described = {r["designation"]: r["description"] for r in _rows(paths, unit, "designations.csv")}
    bom = _rows(paths, unit, "bom.csv")
    differing = {d for r in bom for d in _parts([r["designations"]]) if described[d] not in ("", r["description"])}
    # the item's own description (H1) replaces its part's description in the designations list only
    assert differing == (set() if unit else {"-H1"})
    for r in _rows(paths, unit, "cables.csv"):
        assert r["description"] == described[r["designation"]]
        assert (r["mpn"], r["description"]) in {(b["mpn"], b["description"]) for b in bom}
    assert set(_xml(paths, unit, "Description", "Module")) <= {r["description"] for r in bom}


def test_every_output_prints_a_pin_in_the_text_the_other_outputs_print(written: Written) -> None:
    unit, paths = written
    reference = {r["designation"]: r["reference"] for r in _rows(paths, unit, "designations.csv")}

    def text(designation: str) -> str:
        return designation if unit else reference[designation]

    def pin_text(pin: str) -> str:
        item, name = pin.rsplit(":", 1)
        return f"{text(item)}:{name}"

    def pair(a: str, b: str) -> frozenset[str]:
        return frozenset((a, b))

    wires = {pair(r["from"], r["to"]) for r in _rows(paths, unit, "wires.csv")}
    cores = {pair(_core_end(r, "a"), _core_end(r, "b")) for r in _rows(paths, unit, "cores.csv")}
    plc = {r["pin"]: r["wired_to"] for r in _rows(paths, unit, "plc.csv")}
    terminals = _rows(paths, unit, "terminals.csv")
    known = {reference[d] if unit is None else d for d in reference}
    ends = {*plc.values(), *(e for r in terminals for e in (r["side_a"], r["side_b"])), *(e for w in wires | cores for e in w)}
    for end in ends - {""}:
        assert end in known or end.rsplit(":", 1)[0] in known
    own = {pin_text(p) for p in plc}
    assert {pair(pin_text(p), w) for p, w in plc.items() if w} == {w for w in wires if w & own}
    strip = {text(r["designation"]) for r in terminals}
    assert {pair(text(r["designation"]), r[s]) for r in terminals for s in ("side_a", "side_b") if r[s]} == {w for w in wires | cores if w & strip}


def test_a_channel_name_is_the_same_text_in_the_plc_list_and_the_wago_xml(written: Written) -> None:
    unit, paths = written
    rows = _rows(paths, unit, "plc.csv")
    names = _xml(paths, unit, "Name", "Channel")
    assert names
    # every fixture channel is named and its name is already a cdp name, so the xml prints the list's text unchanged
    assert sorted(names) == sorted(r["signal_name"] or r["channel_name"] for r in rows)


def test_a_far_end_core_cell_is_exactly_the_located_pin(written: Written) -> None:
    unit, paths = written
    assert [_core_end(r, "a") for r in _rows(paths, unit, "cores.csv")] == (["+EXT-H1:1", "+EXT-H1:2"] if unit is None else ["-K1:A1", "-K1:A2"])
