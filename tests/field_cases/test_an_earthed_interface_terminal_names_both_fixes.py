"""Field case: BOUNDARY_UNCONNECTED on an interface PE terminal that only `d.earth` joins.
The bug: the message named no PE alternative, so the engineer could not tell that the terminal may leave the interface.
Fixed by GUIDE-EARTH-BOUNDARY (R3912): a function on a PE net names `interface=False` and the parent's earth wire."""

from typing import Any, NamedTuple

import fransys as fr
from _expected_codes import expect_codes


class _Io(NamedTuple):
    pe: Any


def _unit(interface_device: str) -> Any:
    @fr.unit("demo-earth", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def build(u: Any) -> _Io:
        pe = u.terminal_strip("PE", "DEMO-TB-PE-2.5", 1, interface=True)
        fr.earth(pe[1].outer)
        if interface_device == "lamp":
            u.device("H1", "DEMO-LAMP-24", interface=True)
        return _Io(pe)

    return build


def _messages(kind: str) -> list[str]:
    d = fr.design("demo_parts")
    d.add(_unit(kind), "U1")
    d.device("H9", "DEMO-LAMP-24")
    result = fr.build(d)
    expect_codes(result, "BOUNDARY_UNCONNECTED")
    return [f.message for f in result.findings if f.code == "BOUNDARY_UNCONNECTED"]


def test_a_pe_finding_names_both_fixes() -> None:
    (message,) = [m for m in _messages("pe") if "PE" in m]
    assert "interface=False" in message
    assert "fr.earth" in message


def test_a_non_pe_finding_does_not_name_them() -> None:
    lamp = [m for m in _messages("lamp") if "H1" in m]
    assert lamp
    assert not [m for m in lamp if "interface=False" in m or "fr.earth" in m]
