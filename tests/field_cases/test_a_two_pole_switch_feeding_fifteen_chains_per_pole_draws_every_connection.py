"""Field case (KI-755, SWITCH-PORT-FAN): a two-pole switch feeding chains on each pole draws every connection, no short or dangling end.
v0.22.8: CND 28, DWE 4 at 15+15 and CND 9, DWE 1 at 20+10; the cut tied a bundle's lanes across nets and named a lane under an arrow it never reached.
Rules BUNDLE-ARROW and BUNDLE-LANE-END, designer R1890, R1902, R1904."""

from collections import Counter
from contextlib import nullcontext
from typing import NamedTuple

import fransys as fr
import pytest
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import RD

from fransys_model.kernel import id_namespace

# KI-763 (closed): OUT_OF_PAGE, a row-end tag past the content box, showed at 13+13 and 14+14 on v0.22.9; it is 0 on every shape since.
_CODES = ("CONNECTION_NOT_DRAWN", "DRAWING_SHORTS_NETS", "DANGLING_WIRE_END", "MARKER_UNPLACED", "REFERENCE_NOT_READABLE", "OUT_OF_PAGE")
_CODES += ("INK_WITHOUT_CONDUCTOR",)  # KI-1528: a fan trunk joined X2 terminals no conductor joins
_SHAPES = [
    (15, 15), (13, 13), (14, 14), (16, 16), (17, 17), (10, 20), (12, 18), (18, 12), (19, 11), (20, 10),
    (21, 9), (22, 8), (24, 6), (25, 5), (30, 2), (2, 30), (15, 1), (1, 15), (24, 24), (2, 40), (12, 40),
]  # fmt: skip


class _Io(NamedTuple):
    X1: fr.TerminalStrip


@folded
def _counts(first: int, second: int, salt: str) -> Counter[str]:
    @fr.unit("fan", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def fan(u: fr.Design) -> _Io:
        x1 = u.terminal_strip("X1", "DEMO-TB-2.5", first + second)
        x2 = u.terminal_strip("X2", "DEMO-TB-2.5", first + second)
        s1 = u.device("S1", "DEMO-SWITCH-DC-2P")
        for pole, (a, b) in enumerate(((1, first), (first + 1, first + second)), 1):
            fr.series(x1[a], s1.main.pole(pole), x2[a], wire=(RD, 100))
            for strip in (x1, x2):
                for n in range(a, b):
                    fr.series(strip[n], strip[n + 1], wire=fr.BUSBAR)
        return _Io(x1)

    with id_namespace(salt) if salt != "-" else nullcontext():
        d = fr.design("demo_parts")
        d.add(fan, "U1", location=None)
        return Counter(f.code for f in fr.build(d, unit_document("fan")).findings if f.code in _CODES)


@pytest.mark.parametrize("salt", ["-", "a"])
@pytest.mark.parametrize(("first", "second"), _SHAPES)
def test_a_switch_pole_fan_draws_every_connection_with_no_short_and_no_dangling_end(first: int, second: int, salt: str) -> None:
    assert dict(_counts(first, second, salt)) == {}
