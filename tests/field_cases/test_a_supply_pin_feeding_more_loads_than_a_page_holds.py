"""Field case: one supply pin feeds more lamps than a page holds; references stood on wires that run on, an ERROR from 13 (R7058)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import unit_document


class _Io(NamedTuple):
    pass


@pytest.mark.parametrize("loads", [13, 16, 24])
def test_the_build_holds_no_error(loads: int) -> None:
    @fr.unit("demo-fan", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Fan", number="F-1")
    def fan(u: Any) -> _Io:
        with u.group("G1", "Lamps"):
            supply = u.device("T1", "DEMO-PSU-24")
            for n in range(1, loads + 1):
                lamp = u.device(f"H{n}", "DEMO-LAMP-24")
                fr.series(getattr(supply.output, "+"), lamp.lamp[1])
                fr.series(lamp.lamp[2], getattr(supply.output, "-"))
        return _Io()

    d = fr.design("demo_parts")
    d.add(fan, "U1")
    result = fr.build(d, unit_document("demo-fan"))
    assert result.page_svgs
    assert [f.message for f in fr.check(result) if f.severity is fr.Severity.ERROR] == []
