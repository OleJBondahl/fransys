"""Field case: a box's two supply pins each feed a terminal of one strip run, so both terminals hang under the box (R6960).
The box holds them rigid to each other at two heights, so the run asks no level of them and nothing is dropped."""

from typing import NamedTuple

import fransys as fr
from _model_build_cover import unit_document


class _Io(NamedTuple):
    pass


@fr.unit("demo-supplies", revision=1, interface_version=1, date="2026-12-23", text="first", by="AB")
def _supplies(u: fr.Design) -> _Io:
    run = u.terminal_strip("X1", "DEMO-TB-2.5").run("24V", 2)
    k1 = u.device("K1", "DEMO-CTRL-8")
    fr.series(k1.supply_system.S24V, run[1].inner)
    fr.series(k1.supply_field.F24V1, run[2].outer)
    return _Io()


def test_two_terminals_hung_under_one_box_drop_no_alignment() -> None:
    d = fr.design("demo_parts")
    unit = d.add(_supplies, "U1")
    built = fr.build(d, unit_document(unit))
    assert "ALIGN_DROPPED" not in [f.code for f in built.findings]
