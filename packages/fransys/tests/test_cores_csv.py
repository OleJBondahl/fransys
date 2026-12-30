"""`cores.csv` lists every core of every cable with its ends, pair and spare mark (reports-0005).

The worked example, a paired cable with a one-ended screen, and a unit's cable that stays in the
unit's own build.
"""

from typing import TYPE_CHECKING

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _factory import folded
from _field_shared import relay_cab_with_cable_list
from _model_build_cover import SYSTEM_PAGES, cabinet_document, system_document, unit_document
from board_cab import Open
from fransys.colours import GNYE

from fransys_model.vocab.tables import units as units_table

if TYPE_CHECKING:
    from pathlib import Path

_HEADER = "cable,type,core,colour,pair,end_a,pin_a,end_b,pin_b,note"


def _cores_csv(written: tuple[Path, ...]) -> str:
    (csv,) = [p for p in written if p.name.endswith("cores.csv") and "units" not in p.parts]
    return csv.read_text(encoding="utf-8").replace("\r\n", "\n")


def _lines(text: str) -> list[str]:
    return text.strip().split("\n")


@folded
def _worked(cover: Path | None = None) -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 8, pe="DEMO-TB-PE-2.5")
    pe = x1.run("PE", 2, bridged=True)
    h1 = d.device("H1", "DEMO-PSU-24-PE")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5", length_m=5)
    w1.core(1, x1[1], h1.input.L)
    w1.core(2, x1[2], h1.input.N)
    w1.spare(3, at=x1[7])
    w1.core(GNYE, pe[1], h1.input.PE)
    fr.earth(pe[1])
    return fr.build(d, *(() if cover is None else (fr.document("system", None, pages=SYSTEM_PAGES, cover=cover),)))


@folded
def _paired(cover: Path | None = None) -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 8)
    h1 = d.device("H1", "DEMO-LAMP-24")
    w1 = d.cable("W1", "DEMO-CBL-2X2X0.75-SP", length_m=25)
    w1.core(1, x1[1], h1.lamp[1])
    w1.core(2, x1[2], h1.lamp[2])
    w1.spare(3, at=x1[7])
    w1.spare()
    return fr.build(d, *(() if cover is None else (fr.document("system", None, pages=SYSTEM_PAGES, cover=cover),)))


def test_the_worked_example_lists_every_core_with_its_ends(tmp_path: Path) -> None:
    text = _cores_csv(fr.write(_worked(), tmp_path))
    ends = ("BN,,-H1,L,-X1,1,", "BK,,-H1,N,-X1,2,", "GY,,-X1,7,,,spare", "GNYE,,-H1,PE,-X1,PE:1,")
    assert _lines(text) == [_HEADER, *(f"-W1,4G1.5,{n},{end}" for n, end in enumerate(ends, 1))]


def test_a_paired_cable_prints_its_pairs_and_the_spare(tmp_path: Path) -> None:
    lines = _lines(_cores_csv(fr.write(_paired(), tmp_path)))
    assert lines[0] == _HEADER
    assert "-W1,2x2x0.75, screened pairs,3,WH,P2,-X1,7,,,spare" in [line.replace('"', "") for line in lines]


def _cable_box(name: str):
    @fr.unit(name, revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def box(u: fr.Design) -> Open:
        k1, k2 = u.device("K1", "DEMO-RLY-2CO-24"), u.device("K2", "DEMO-RLY-2CO-24")
        u.cable(f"W{name[-1]}", "DEMO-CBL-4G1.5", length_m=1).core(1, k1.coil.A1, k2.coil.A1)
        return Open()

    return box


@pytest.mark.rule("CORES-CSV-UNIT-CABLES")
def test_each_export_set_holds_its_own_cables_and_the_system_list_the_cable_pulled_on_site(tmp_path: Path) -> None:
    """Two units with a cable each and one cable on site: the default write gives each set its own."""
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    cab = d.location("CAB", "Cabinet")
    d.add(_cable_box("demo-box-1"), "U1", location=cab)
    d.add(_cable_box("demo-box-2"), "U2", location=cab)
    h1, h2 = d.device("H1", "DEMO-LAMP-24"), d.device("H2", "DEMO-LAMP-24")
    d.cable("W9", "DEMO-CBL-4G1.5", length_m=5).core(1, h1.lamp[1], h2.lamp[1])
    written = fr.write(fr.build(d, system_document(), unit_document("demo-box-1"), unit_document("demo-box-2")), tmp_path)
    for kind in ("cores.csv", "cables.csv"):
        named = {
            p.relative_to(tmp_path).parts[:-2]: {row[:3] for row in _lines(p.read_text(encoding="utf-8"))[1:]}
            for p in written
            if p.name.endswith(kind)
        }
        assert named == {(): {"-W9"}, ("units", "demo-box-1"): {"-W1"}, ("units", "demo-box-2"): {"-W2"}}


@pytest.mark.rule("CORES-CSV-UNIT-CABLES")
def test_a_current_loop_through_two_groups_draws_as_one_column() -> None:
    """The supply feeds a contact of one group and a lamp of the other: both stand on one column of one page."""
    d = fr.design("demo_parts", location="C1")
    psu = d.device("G1", "DEMO-PSU-24")
    with d.group("F1", "Switch"):
        k = d.device("K1", "DEMO-RLY-2CO-24")
        fr.series(getattr(psu.output, "+"), k.co_1[11], wire=("RD", 0.75))
    with d.group("F2", "Lamp"):
        lamp = d.device("H1", "DEMO-LAMP-24")
        fr.series(k.co_1[14], lamp.lamp[1], wire=("RD", 0.75))
        fr.series(lamp.lamp[2], getattr(psu.output, "-"), wire=("BU", 0.75))
    (drawing,) = drawn_pages(fr.build(d, cabinet_document(d.location("C1", "Cabinet"))).model).values()
    xs = {t.text: s.x for t in drawing.texts if t.text in ("-K1", "-H1") for s in drawing.symbols if s.id == t.owner}
    assert xs["-K1"] == xs["-H1"]


def test_a_units_cable_is_in_the_units_cores_csv_only(tmp_path: Path) -> None:
    assert units_table(relay_cab_with_cable_list().model)
    written = fr.write(relay_cab_with_cable_list(), tmp_path / "system")
    assert _lines(_cores_csv(written)) == [_HEADER]
    (default_own,) = [p for p in written if p.name.endswith("cores.csv") and "units" in p.parts]
    assert [row.split(",")[0:3:2] for row in _lines(default_own.read_text(encoding="utf-8").replace("\r\n", "\n"))[1:]] == [
        ["-W1", "1"],
        ["-W1", "2"],
    ]
    own = _lines(_cores_csv(fr.write(relay_cab_with_cable_list(), tmp_path / "unit", unit="demo-cab")))
    assert [row.split(",")[0:3:2] for row in own[1:]] == [["-W1", "1"], ["-W1", "2"]]
