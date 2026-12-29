"""`cores.csv` lists every core of every cable with its ends, pair and spare mark (reports-0005).

The worked example, a paired cable with a one-ended screen, and a unit's cable that stays in the
unit's own build.
"""

from typing import TYPE_CHECKING

import fransys as fr
from _factory import folded
from _field_shared import relay_cab_with_cable_list
from _model_build_cover import SYSTEM_PAGES
from fransys.colours import GNYE

from fransys_model.vocab.tables import units as units_table

if TYPE_CHECKING:
    from pathlib import Path

_HEADER = "cable,core,colour,pair,end_a,end_b,note"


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
    assert text == (f"{_HEADER}\n-W1,1,BN,,-H1:L,-X1:1,\n-W1,2,BK,,-H1:N,-X1:2,\n-W1,3,GY,,-X1:7,,spare\n-W1,4,GNYE,,-H1:PE,-X1:PE:1,\n")


def test_a_paired_cable_prints_its_pairs_and_the_spare(tmp_path: Path) -> None:
    lines = _lines(_cores_csv(fr.write(_paired(), tmp_path)))
    assert lines[0] == _HEADER
    assert "-W1,3,WH,P2,-X1:7,,spare" in lines


def test_a_units_cable_is_in_the_units_cores_csv_only(tmp_path: Path) -> None:
    assert units_table(relay_cab_with_cable_list().model)
    written = fr.write(relay_cab_with_cable_list(), tmp_path / "system")
    assert _lines(_cores_csv(written)) == [_HEADER]
    (default_own,) = [p for p in written if p.name.endswith("cores.csv") and "units" in p.parts]
    assert [row.split(",")[:2] for row in _lines(default_own.read_text(encoding="utf-8").replace("\r\n", "\n"))[1:]] == [["-W1", "1"], ["-W1", "2"]]
    own = _lines(_cores_csv(fr.write(relay_cab_with_cable_list(), tmp_path / "unit", unit="demo-cab")))
    assert [row.split(",")[:2] for row in own[1:]] == [["-W1", "1"], ["-W1", "2"]]
