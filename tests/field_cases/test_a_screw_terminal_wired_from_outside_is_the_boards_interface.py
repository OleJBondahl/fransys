"""A board's screw terminal wired from outside is its interface, as its connector is: drawn, and no unit refusal (R6834)."""

from typing import NamedTuple

import fransys as fr
import pytest

from fransys_model.derive import schematic_functions
from fransys_model.vocab.tables import functions, items


class Nothing(NamedTuple):
    pass


def _plant(d):
    a1 = d.device("A1", "DEMO-PCB-IO")
    t1 = d.device("T1", "DEMO-OVERLOAD-A2", parent=a1)
    p1 = d.device("P1", "DEMO-CONN-2P")
    fr.series(p1.x1[1], t1.a2)
    fr.series(p1.x1[2], d.device("J1", "DEMO-CONN-2P", parent=a1).x1[1])


@fr.unit("demo-cabinet", revision=1, interface_version=1, date="2026-01-01", text="first release", by="AB", title="Demo", number="DC-1")
def _cabinet(c):
    _plant(c)
    return Nothing()


@pytest.mark.parametrize("in_a_unit", [True, False])
def test_a_screw_terminal_wired_from_outside_is_the_boards_interface(*, in_a_unit: bool) -> None:
    design = fr.design("demo_parts")
    if in_a_unit:
        design.add(_cabinet, "U1")
    else:
        _plant(design)
    result = fr.build(design)
    drawn = {t.code for f in schematic_functions(result.model) if (t := items(result.model)[functions(result.model)[f].item].tag)}
    refused = "BOARD_SHARES_UNIT" in {finding.code for finding in result.findings}
    assert ("T" in drawn, refused) == (True, False)
