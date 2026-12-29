"""Field case: an io-board unit with a 4-terminal strip whose terminals 1 and 2 are wired through a lamp, and 3 and 4 declared unused.
The bug: the container skipped terminal 1 and took spare terminal 3, leaving 1 open and giving UNUSED_POINT_WIRED on 3.
Fixed by author-0040, a strip passed across a unit boundary takes the first terminal wired inside and free outside, never a spare."""

from typing import Any, NamedTuple

import fransys as fr
from _factory import folded
from fransys.colours import BU

CTRL = (BU, 0.75)


class _Io(NamedTuple):
    x1: fr.TerminalStrip


@fr.unit("io-board", revision=1, interface_version=1, date="2026-01-01", text="First", by="XX")
def _io_board(c: fr.Design) -> _Io:
    x1 = c.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 4, interface=(1, 2), unused=(3, 4))
    h1 = c.device("H1", "DEMO-LAMP-24")
    fr.series(x1, h1.lamp, x1, wire=CTRL)
    return _Io(x1)


@folded
def _built() -> tuple[tuple[str, ...], frozenset[str]]:
    """The check codes, and the numbers of the unit's terminals that carry a conductor."""
    d = fr.design("demo_parts")
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output)
    io = d.add(_io_board, "U2")
    fr.series(dc.plus, io.x1, wire=CTRL)
    fr.series(io.x1, dc.minus, wire=CTRL)
    result = fr.build(d)
    model = result.model
    conductors: list[Any] = list(model.tables["conductor"].values())
    keys = (model.key_of(end) or () for c in conductors for end in (c.a, c.b))
    landed = frozenset(str(key[:-4][-1]) for key in keys if key[:1] == ("U2",) and "terminal" in key)
    return tuple(f.code for f in fr.check(result)), landed


def test_the_boundary_terminals_are_connected_across() -> None:
    """Terminals 1 and 2 are taken."""
    assert _built()[1] == {"1", "2"}


def test_a_declared_spare_is_not_taken() -> None:
    """Terminals 3 and 4 stay unused, so nothing contradicts a declaration."""
    assert "UNUSED_POINT_WIRED" not in _built()[0]
