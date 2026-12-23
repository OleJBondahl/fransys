"""Field case: three change-over relays with contacts chained through terminals from a bridged supply run.
The bug: a straight column wire ran along a contact's outline through a pin of another net (WIRE_OVER_TERMINAL_TIP).
Fixed by the guard moving a fixed wire off a pin tip it gets no dot at (G06-WIRES)."""

from typing import Any

import fransys as fr
from _factory import folded
from _field_designs import assert_every_connection_drawn, drawn_findings
from _model_build_cover import unit_document


@folded
def _built() -> Any:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    supply = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
    x2 = d.terminal_strip("X2", "DEMO-TB-2.5").run("T", 2)
    k1, k2, k3 = (d.device(f"K{i}", "DEMO-RLY-2CO-24") for i in (1, 2, 3))
    fr.series(supply, k1.co_2[21])
    fr.series(k1.co_2[22], x2[1], k3.co_1[11])
    fr.series(k3.co_1[12], k1.co_1[11])
    fr.series(k1.co_1[14], x2[2], k2.co_1[11])
    return fr.build(d, unit_document(cab))


def test_no_wire_passes_a_pin_tip_and_every_connection_is_drawn() -> None:
    result = _built()
    assert "WIRE_OVER_TERMINAL_TIP" not in {f.code for f in drawn_findings(result)}
    assert_every_connection_drawn(result)
