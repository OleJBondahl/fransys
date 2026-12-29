"""Field case: a mated plug pin, its neighbour on earth, keeps a drawn end when its wire is given up.
The pair of a given-up cross link counted as a drawn wire, so the reference stepped aside and lost its lead (CONNECTION_NOT_DRAWN,
REFERENCE_NOT_READABLE); cut_stands now leaves such a pair out of the wired pairs."""

from typing import NamedTuple

import fransys as fr
from _model_build_cover import unit_document

_WIRE = (fr.colours.BU, 0.5)


class _Plug(NamedTuple):
    X: fr.Device


def test_a_mated_plug_pin_whose_wire_is_given_up_keeps_its_reference() -> None:
    @fr.unit("demo-ends", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
    def ends(u: fr.Design) -> _Plug:
        return _Plug(u.device("J1", "DEMO-HSG-4M", interface=True))

    @fr.unit("demo-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
    def board(u: fr.Design) -> _Plug:
        x1 = u.device("X1", "DEMO-HSG-4F", interface=True)
        x3 = u.device("X3", "DEMO-PLUG-8")
        x5 = u.device("X5", "DEMO-CONN-4P")
        q1 = u.device("Q1", "DEMO-MCB-2P")
        x10 = u.terminal_strip("X10", "DEMO-TB-2.5", 4)
        fr.series(x1.x1[1], x10[1], x3.x1[8], wire=_WIRE)
        fr.earth(x1.x1[2])
        for a, b in ((x5.x1[1], q1.main[1]), (x5.x1[2], q1.main[3]), (q1.main[2], x3.x1[7]), (q1.main[4], x3.x1[6])):
            fr.series(a, b, wire=_WIRE)
        fr.mate(x1, u.add(ends, "U123456789").X)
        return _Plug(x1)

    d = fr.design("demo_parts", location="CAB")
    built = fr.build(d, unit_document(d.add(board, "U1")))
    assert [f.code for f in fr.check(built) if f.severity.name == "ERROR"] == []
    assert "OVERLAP" not in [f.code for f in built.findings]  # the reference clears the earthed neighbour's PE circle
