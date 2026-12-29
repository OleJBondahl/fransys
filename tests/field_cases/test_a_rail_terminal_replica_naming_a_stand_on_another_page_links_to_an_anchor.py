"""Field case: a unit with bridged rail terminals and a supply inside, held with two lamps by an outer unit that one document prints.
The bug: `fr.write` raised TypstError (label `<p3:5A>` does not exist), since the replica's where text links to its stand's cell, which has no anchor.
Fix: page_nav._target_cells anchors each stand cell a where text names (KI-1545)."""

from typing import TYPE_CHECKING, NamedTuple

import fransys as fr
from _field_designs import fc_design, written_pdf
from _model_build_cover import CABINET_PAGES

if TYPE_CHECKING:
    from pathlib import Path


class _Io(NamedTuple):
    rail: tuple[fr.TerminalBlock, ...]


@fr.unit("demo-rail-inner", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _inner(u: fr.Design) -> _Io:
    psu = u.device("T1", "DEMO-PSU-24")
    lamp = u.device("P1", "DEMO-LAMP-24")
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True)
    plus, minus = x1.run("24V", 2, bridged=True, rail=fr.L_PLUS), x1.run("GND", 2, bridged=True, rail=fr.M)
    dc = u.dc_supply("24V", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    fr.series(dc.plus.pin, plus[1].inner, wire=("RD", 0.75))
    fr.series(dc.minus.pin, minus[1].inner, wire=("BK", 0.75))
    fr.series(plus[1].inner, lamp.lamp[1], wire=("RD", 0.75))
    fr.series(minus[1].inner, lamp.lamp[2], wire=("BK", 0.75))
    return _Io((plus[1], plus[2], minus[1], minus[2]))


@fr.unit("demo-rail-outer", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _outer(u: fr.Design) -> _Io:
    io = u.add(_inner, "U1")
    lamps = (u.device("H1", "DEMO-LAMP-24"), u.device("H2", "DEMO-LAMP-24"))
    for pair, pole in ((io.rail[:2], "1"), (io.rail[2:], "2")):
        for terminal, lamp in zip(pair, lamps, strict=True):
            fr.series(terminal.outer, getattr(lamp.lamp, pole), wire=("RD", 0.75))
    return _Io(())


def test_the_write_completes_when_a_replica_names_a_stand_on_another_page(tmp_path: Path) -> None:
    """The replica of a rail terminal names the cell of its stand on another page of the same pdf; that cell is anchored."""
    d = fc_design("Rail replica", location="C1")
    d.location("C1", "Cabinet")
    d.add(_outer, "U2")
    (tmp_path / "o.md").write_text("# Outer\n", encoding="utf-8")
    result = fr.build(d, fr.document("demo-rail-outer", "demo-rail-outer", pages=CABINET_PAGES, cover=tmp_path / "o.md"))
    assert written_pdf(result, tmp_path).exists()
