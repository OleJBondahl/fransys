"""Field case (R7549, GUARD-BY-NET): a jog ran over the reference at the next pin of its own connector,
because the wire guard excepted a reference by the symbol it stands on and not by its net."""

from typing import Any, NamedTuple

import fransys as fr
from _field_designs import drawn_findings, fc_unit
from _model_build_cover import unit_document

_PAIRS = "3.4=K3.A2 5.3=K4.A2 5.1=K6.A2 3.1=K3.21 4.3=K4.21 6.4=K6.21 6.3=K7.21 5.2=F1.1 4.2=K6.24 6.2=K7.A1 2.2=K7.24"


class _NoPorts(NamedTuple):
    pass


@fc_unit("demo-supply-board")
def _board(d: Any) -> _NoPorts:
    d.layout.profile(hide_unused_pins=True)
    k = {f"K{i}": d.device(f"K{i}", "DEMO-RLY-2CO-24") for i in range(3, 8)}
    fuse = d.device("F1", "DEMO-FUSE-HOLDER-PCB").element
    x = {str(i): d.device(f"X{i}", "DEMO-CONN-4P").x1 for i in range(2, 7)}
    pins = {f"{n}.{p}": getattr(r, a)[p] for n, r in k.items() for a, p in (("co_2", 21), ("co_2", 24))}
    pins |= {f"{n}.{p}": getattr(r.coil, p) for n, r in k.items() for p in ("A1", "A2")} | {"F1.1": fuse[1]}
    feed = (x["4"][1], fuse[2], pins["K3.24"], pins["K5.24"], pins["K5.A1"], pins["K4.24"])
    fr.series(*feed, wire=fr.BUSBAR, node="P24")
    for connector, pin in (pair.split("=") for pair in _PAIRS.split()):
        fr.series(x[connector[0]][int(connector[2])], pins[pin], wire=fr.BUSBAR)
    return _NoPorts()


def test_no_wire_runs_over_the_reference_at_the_next_pin_of_its_connector() -> None:
    d = fr.design("demo_parts")
    built = fr.build(d, unit_document(d.add(_board, "U1")))
    assert [f.message for f in drawn_findings(built) if f.code == "WIRE_OVER_REFERENCE"] == []
