"""Field case: an open core on a PE-role port whose net is a loose control wire is a spare.
The bug: the core counted as earthed because the port's role is PE, so the core read as earthed on a loose wire.
Fixed by G2 (EARTH-04, EARTH-05), "earthed" means "on the PE net", so the core is a spare."""

import fransys as fr
from fransys.colours import BK, BN

from fransys_model import derive as model_derive


def _build() -> fr.BuildResult:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
    m1 = d.device("M1", "DEMO-MOTOR-4KW")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    fr.series(m1.motor["PE"], x1[1], wire=(BK, 1.5))
    w1.spare(BN, at=m1.motor["PE"])
    return fr.build(d)


def test_the_core_is_listed_as_a_spare() -> None:
    model = _build().model
    (cable,) = fr.derive.cable_items(model)
    (row,) = model_derive.open_core_rows(model, cable)
    assert (row.colour, row.spare) == (BN, True)
