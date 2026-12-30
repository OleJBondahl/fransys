"""Small circuits and checks that several field cases build or run alike: I/O, board and plug units, a feeder, a PLC card, wire crossings."""

import functools
import itertools
from collections import Counter
from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
from _expected_codes import DECLARED
from fransys.colours import BK

fc_unit = functools.partial(fr.unit, revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")  # `@fc_unit(name, **override)`


def fc_design(  # noqa: PLR0913 -- one keyword per project and revision field the designs vary, typed so a wrong key is a TypeError
    title: str,
    location: str | None = None,
    *,
    number: str = "P-1",
    customer: str = "Example Co",
    author: str = "OJB",
    date: str = "2026-10-14",
    text: str = "First issue",
    created: str = "XX",
) -> fr.Design:
    """A demo-parts design with its project and first revision set; number, customer and author override the defaults."""
    d = fr.design("demo_parts", location=location)
    d.project(title=title, number=number, customer=customer, author=author, revision=1)
    d.revision(1, date=date, text=text, created=created)
    return d


def written_pdf(result: fr.BuildResult, root: Path) -> Path:
    """Write `result` under `root` (exports in `out`, intermediates in `inter`) and return its one pdf."""
    fr.write(result, out_dir=root / "out", intermediates=root / "inter")
    (pdf,) = (root / "out").glob("*.pdf")
    return pdf


class Io(NamedTuple):
    X1_L1: Any
    X2_L2: Any


def io(d: fr.Design) -> Io:
    a1 = d.device("A1", "DEMO-IO-2X", interface=True)
    return Io(a1.x1, a1.x2)


class Plug(NamedTuple):
    X1: Any


def lamped_plug(u: fr.Design) -> Plug:
    """A unit's interface connector with a lamp on its pin 8."""
    x = u.device("X1", "DEMO-PLUG-8", interface=True)
    fr.series(x.x1[8], u.device("P1", "DEMO-LAMP-24").lamp[1], wire=(BK, 0.5))
    return Plug(x)


class BoardIo(NamedTuple):
    J1: fr.Device


def board(u: fr.Design) -> BoardIo:
    """A PCB with an interface connector wired to a lamp."""
    pcb = u.device("A1", "DEMO-PCB-IO")
    j1 = u.device("X2", "DEMO-CONN-2P", parent=pcb, interface=True)
    h1 = u.device("H1", "DEMO-LAMP-24", parent=pcb)
    fr.series(j1["1"], h1["1"], wire=(BK, 0.75))
    fr.series(j1["2"], h1["2"], wire=(BK, 0.75))
    return BoardIo(j1)


def bridged_feeder() -> tuple[Any, Any, Any, Any]:
    d = fr.design("demo_parts", location="C1")
    x0 = d.terminal_strip("X3", "DEMO-TB-2.5", 4)
    ac = d.ac_supply("400V", 230, x0[1], x0[2], x0[3], n=x0[4])
    return d, ac, d.device("Q90", "DEMO-MCB-3P"), d.terminal_strip("X1", "DEMO-TB-2.5")


def plc_di_design(feeds: int = 16) -> tuple[fr.Design, Any, Any]:
    """A design with a flagged 24 V rail of one point per feed (a point takes one conductor), and a 16-channel input card."""
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    live = d.terminal_strip("X1", "DEMO-TB-2.5", feeds + 1).run("P", feeds + 1, bridged=True, rail=fr.L_PLUS)
    zero = d.terminal_strip("X2", "DEMO-TB-2.5", 2).run("M", 2, bridged=True, rail=fr.M)
    d.dc_supply("24VDC", plus=live[1], minus=zero[1], voltage=24)
    return d, live, d.device("A1", "DEMO-PLC-DI-16")


def wire_crossings(wires: tuple[Any, ...]) -> int:
    """Horizontal-over-vertical crossings, strictly inside both segments, between drawn wires."""
    found = 0
    for one, two in itertools.combinations(wires, 2):
        for (a0, a1), (b0, b1) in itertools.product(itertools.pairwise(one.points), itertools.pairwise(two.points)):
            if (a0[1] == a1[1]) == (b0[1] == b1[1]):
                continue
            (h0, h1), (v0, v1) = ((a0, a1), (b0, b1)) if a0[1] == a1[1] else ((b0, b1), (a0, a1))
            found += min(h0[0], h1[0]) < v0[0] < max(h0[0], h1[0]) and min(v0[1], v1[1]) < h0[1] < max(v0[1], v1[1])
    return int(found)


def drawn_findings(result: fr.BuildResult) -> tuple[fr.Finding, ...]:
    """`fr.check(result)` once the build drew pages and shows no undeclared ERROR: a 0 counted from 0 drawings counts nothing (R5037)."""
    assert result.page_svgs, "the build drew no page, so a count of 0 proves nothing"
    found = fr.check(result)
    stray = {f.code for f in found if f.severity.name == "ERROR"} - DECLARED
    assert not stray, f"the build shows ERROR {sorted(stray)} before any count: declare it with expect_codes or fix it"
    return found


def assert_every_connection_drawn(result: fr.BuildResult) -> None:
    """The read-back of the drawn netlist: no conductor end undrawn, no two nets drawn as one (R4915)."""
    found = Counter(f.code for f in drawn_findings(result))
    assert (found["CONNECTION_NOT_DRAWN"], found["DRAWING_SHORTS_NODES"]) == (0, 0)
