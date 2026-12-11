"""Two switch chains join at one terminal inside a unit; the system cables each of the unit's two inlets.

The SYSTEM document draws every wire end of the unit placed from its release."""

from __future__ import annotations

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest

pytestmark = pytest.mark.rule("ROUTING")


class _Box(NamedTuple):
    inlets: tuple[fr.Device, fr.Device]


@fr.unit("demo-join-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _box(d: fr.Design) -> _Box:
    join = d.terminal_strip("XJ", "DEMO-TB-2.5").run("J", 1)[1]
    inlets = []
    for n in (1, 2):
        inlet = d.device(None, "JOIN-INLET", name=f"in{n}", interface=True)
        first = d.device(f"Q{n}1", "JOIN-SWITCH")
        second = d.device(f"Q{n}2", "JOIN-SWITCH")
        fr.series(inlet.main["internal"], first.main["A1"])
        fr.series(first.main["A2"], second.main["A1"])
        fr.series(second.main["A2"], join.inner)
        inlets.append(inlet)
    return _Box((inlets[0], inlets[1]))


def _system(tmp_path: Path, *, cabled: bool) -> fr.BuildResult:
    d = fr.design("demo_parts", "join_parts", location="PLANT")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    box = d.add(_box, "U1", from_release=True)
    if cabled:
        strip = d.terminal_strip("XP", "DEMO-TB-2.5").run("P", 2)
        for n, inlet in enumerate(box.inlets, start=1):
            cable = d.cable(f"W{n}", "DEMO-CBL-3X0.34", length_m=5)
            fr.pair((strip[n],), cable, (inlet.main["external"],))
    else:
        d.unused(*(inlet.main for inlet in box.inlets))
    (tmp_path / "c.md").write_text("# Plant\n", encoding="utf-8")
    return fr.build(d, fr.document(fr.DocumentPreset.SYSTEM, None, cover=tmp_path / "c.md"))


def _errors(result: fr.BuildResult) -> list[str]:
    return sorted(f.code for f in result.findings if f.severity.name == "ERROR")


def test_the_unit_with_its_inlets_unused_has_no_error(tmp_path: Path) -> None:
    assert _errors(_system(tmp_path, cabled=False)) == []


def test_the_unit_with_both_inlets_cabled_has_no_dangling_wire_end(tmp_path: Path) -> None:
    assert _errors(_system(tmp_path, cabled=True)) == []
