"""Field case (R7474 add.2, OWN-WIRE-PAST-CUT-TAG): another net's reference walked between two coil pins and their tags,
and the coil return bus, finding its row taken, went out past the tags and over them."""

from typing import Any, NamedTuple

import fransys as fr
from _field_designs import drawn_findings, fc_design, fc_unit
from _model_build_cover import unit_document


class _Ports(NamedTuple):
    X1: Any
    X2: Any
    X3: Any


@fc_unit("demo-bus-board")
def _board(d: Any) -> _Ports:
    pcb = d.device(None, "DEMO-PCB-IO", name="board")
    x1, x2, x3 = (d.device(f"X{i}", "DEMO-CONN-4P", parent=pcb, interface=True) for i in (1, 2, 3))
    f1, f2 = (d.device(f"F{i}", "DEMO-FUSE-HOLDER-PCB", parent=pcb) for i in (1, 2))
    k = [d.device(f"K{i}", "DEMO-RLY-2CO-24", parent=pcb) for i in range(1, 17)]
    link, co, out1, out2 = k[13].coil.A1, k[0].co_1[11], f1.element[2], f2.element[2]
    for a, b in ((link, out1), (out1, out2), (x1.x1[1], co), (co, x2.x1[1]), (link, x1.x1[1]), (x3.x1[1], f1.element[1]), (x3.x1[2], f2.element[1])):
        fr.series(a, b, wire=fr.BUSBAR)
    for relay in (*k[1:13], *k[14:]):
        fr.series(k[0].co_1[14], relay.coil.A1, wire=fr.BUSBAR)
    fr.series(x2.x1[2], *(relay.coil.A2 for relay in k), wire=fr.BUSBAR)
    return _Ports(x1, x2, x3)


def test_no_wire_runs_over_a_reference_where_a_bus_passes_under_tags() -> None:
    d = fc_design("Box")
    d.add(_board, "B1")
    built = fr.build(d, unit_document("demo-bus-board"))
    assert [f.message for f in drawn_findings(built) if f.code == "WIRE_OVER_REFERENCE"] == []
