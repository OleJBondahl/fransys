"""Field case: a motor's power path runs through a cable whose fourth core is green-yellow, to the load's PE pin.
The bug: the core landed only with a PE terminal on the strip before the cable, else a no-PE error or GNYE_NOT_PE.
Fixed by author-0044, the far end lands on the load's PE port and the near end on the next free PE terminal or an earth."""

from typing import Any

import fransys as fr
import pytest
from fransys.colours import BK, GNYE


def _build(*, strip: str | None = "pe"):
    """The motor starter's power path; `strip` is `"pe"`, `"plain"` or `None` (no strip)."""
    d = fr.design("demo_parts")
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    q0, q1 = d.device("Q2", "DEMO-MCB-3P"), d.device("Q1", "DEMO-CTR-3P-24")
    f1 = d.device("F1", "DEMO-OVERLOAD-3P")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    m1 = d.device("M1", "DEMO-MOTOR-4KW")
    path: list[object] = [ac, q0.element, q1.main, f1.main]
    if strip is not None:
        pe: dict[str, Any] = {"pe": "DEMO-TB-PE-2.5"} if strip == "pe" else {}
        path.append(d.terminal_strip("X1", "DEMO-TB-2.5", **pe))
    fr.series(*path, w1, m1, wire=(BK, 2.5))
    return d, w1, m1, x0


def test_a_later_wire_to_the_motors_pe_pin_names_the_series() -> None:
    _, _, m1, x0 = _build()
    with pytest.raises(fr.AuthorError, match=r"M1.*fr\.series\(400V, Q2, Q1, F1, X1, W1, M1\)"):
        fr.series(m1.motor.PE, x0[1].inner, wire=(GNYE, 2.5))


def test_a_later_core_call_for_the_pe_core_names_the_series() -> None:
    _, w1, m1, x0 = _build()
    with pytest.raises(fr.AuthorError, match=r"fr\.series\(400V, Q2, Q1, F1, X1, W1, M1\)"):
        w1.core(GNYE, m1.motor.PE, x0[1])


def test_a_second_wire_onto_the_motors_pe_pin_through_a_cable_names_the_series() -> None:
    d, _, m1, x0 = _build()
    w2 = d.cable("W2", "DEMO-CBL-4G1.5")
    with pytest.raises(fr.AuthorError, match=r"M1:PE already has the protective core.*fr\.series"):
        w2.core(GNYE, m1.motor.PE, x0[2])
