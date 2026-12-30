"""Field case (R7380): lamps between one supply unit's L and N, more than a page row holds: no connection is lost and none drawn twice."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _model_build_cover import unit_document


class _Io(NamedTuple):
    pass


def lamp_fan(loads: int) -> fr.BuildResult:
    """A unit whose `loads` lamps each go from the supply unit's input.L to its input.N, fed by one AC supply."""

    @fr.unit("demo-fan", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Fan", number="F-1")
    def fan(u: Any) -> _Io:
        with u.group("G1", "Lamps"):
            psu = u.device("T1", "DEMO-PSU-24")
            lamps = [u.device(f"H{n}", "DEMO-LAMP-24") for n in range(1, loads + 1)]
        u.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
        for lamp in lamps:
            fr.series(psu.input.L, lamp.lamp[1])
            fr.series(lamp.lamp[2], psu.input.N)
        return _Io()

    d = fr.design("demo_parts")
    d.add(fan, "U1")
    return fr.build(d, unit_document("demo-fan"))


@pytest.mark.parametrize("loads", [16, 24])
def test_every_connection_of_the_lamps_is_drawn_once(loads: int) -> None:
    result = lamp_fan(loads)
    expect_codes(result)
    lost = {"CONNECTION_NOT_DRAWN", "CONNECTION_DRAWN_TWICE", "WIRE_OVER_REFERENCE"}
    assert [f.message for f in fr.check(result) if f.code in lost or f.severity is fr.Severity.ERROR] == []
