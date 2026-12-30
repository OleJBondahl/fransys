"""Field case: one supply pin feeds more lamps than a page holds; a reference on a running wire: ERROR from 13, warning from 14 (R7058, R7227)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import unit_document


class _Io(NamedTuple):
    pass


def lamp_fan(loads: int, *, fused: bool = False) -> fr.BuildResult:
    """A unit whose one supply pin pair feeds `loads` lamps, with `fused` all behind one fuse."""

    @fr.unit("demo-fan", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Fan", number="F-1")
    def fan(u: Any) -> _Io:
        with u.group("G1", "Lamps"):
            supply = u.device("T1", "DEMO-PSU-24")
            feed = getattr(supply.output, "+")
            if fused:
                fuse = u.device("F1", "DEMO-FUSE-DC-160")
                fr.series(feed, fuse.element[1])
                feed = fuse.element[2]
            for n in range(1, loads + 1):
                lamp = u.device(f"H{n}", "DEMO-LAMP-24")
                fr.series(feed, lamp.lamp[1])
                fr.series(lamp.lamp[2], getattr(supply.output, "-"))
        return _Io()

    d = fr.design("demo_parts")
    d.add(fan, "U1")
    return fr.build(d, unit_document("demo-fan"))


@pytest.mark.parametrize("loads", [13, 14, 16, 24])
def test_the_build_holds_no_error_and_no_wire_over_a_reference(loads: int) -> None:
    result = lamp_fan(loads)
    assert result.page_svgs
    found = fr.check(result)
    assert [f.message for f in found if f.severity is fr.Severity.ERROR or f.code == "WIRE_OVER_REFERENCE"] == []


@pytest.mark.parametrize("loads", [13, 14, 16])
def test_a_fan_behind_one_fuse_draws_every_connection(loads: int) -> None:
    """R7387; at 14 a cut piece holds two lanes no conductor joins, each on its own conductor to one far pin: one pair serves both (R7398)."""
    result = lamp_fan(loads, fused=True)
    assert result.page_svgs
    found = fr.check(result)
    assert [f.message for f in found if f.severity is fr.Severity.ERROR or f.code == "WIRE_OVER_REFERENCE"] == []
