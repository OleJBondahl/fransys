"""Field case: a cabinet sheets a group that also holds a nested board; the board sheets a group of its own.
The bug: each set took every sheet call whose group it drew, so the board's own set was cut at the cabinet's group."""

from typing import Any, NamedTuple

import fransys as fr
from _dd_core import pages_with
from _model_build_cover import unit_document


class _Out(NamedTuple):
    X1: Any


def _lamps(d: fr.Design, n: int) -> None:
    k, h, g = d.device(f"K{n}", "DEMO-RLY-2CO-24"), d.device(f"H{n}", "DEMO-LAMP-24"), d.device(f"G{n}", "DEMO-PSU-24")
    fr.series(getattr(g.output, "+"), k.co_1[11], h.lamp[1], wire=("BU", 0.5))
    fr.series(h.lamp[2], getattr(g.output, "-"), wire=("BU", 0.5))


@fr.unit("demo-held-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _board(u: fr.Design) -> _Out:
    strip = u.terminal_strip("X1", "DEMO-TB-2.5", 1, interface=True)
    with u.group("N", "N") as n:
        _lamps(u, 7)
    with u.group("M", "M") as m:
        _lamps(u, 9)
    _lamps(u, 8)
    fr.layout.order(n, m)
    fr.layout.sheet(n)
    return _Out(strip)


@fr.unit("demo-held-cab", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _cab(u: fr.Design) -> _Out:
    with u.group("P", "P") as p:
        _lamps(u, 1)
    with u.group("G", "G") as g:
        _lamps(u, 2)
        a = u.add(_board, "A1")
    fr.layout.order(p, g)
    fr.layout.sheet(g)
    return _Out(a.X1)


def test_a_sheet_acts_in_the_sets_of_the_unit_that_writes_it() -> None:
    design = fr.design("demo_parts")
    result = fr.build(design, unit_document(design.add(_cab, "C1")))
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
    k1, k2, k9, k7, k8 = (set(pages_with(result.model, f"-K{n}")) for n in (1, 2, 9, 7, 8))
    assert not k1 & k2  # the cabinet's sheet starts a page in the cabinet's set
    assert not k9 & k7  # the board's own sheet acts in the board's set
    assert k8 == k9  # the cabinet's sheet does not: K8, of the cabinet's group, stays with K9
