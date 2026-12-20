"""Field case: two boards (two unit scopes) each name net "Q1_AUX_A" from their netlist, and a harness cable may join them.
The bug: `d.series` had no `node=`, so a pin's net name could not be stated at all.
Fixed by SERIES-NET (R3827, R3999): a name is one net in a scope; across scopes it stays two and joins only through a cable core."""

from typing import NamedTuple

import fransys as fr
from _expected_codes import expect_codes
from _model_build_cover import unit_document
from fransys.colours import BK

from fransys_model.derive import net_of
from fransys_model.vocab.tables import nodes


class Io(NamedTuple):
    X7: fr.Device


def _board(u):
    x7 = u.device("X7", "DEMO-HSG-4F", interface=True, contacts="DEMO-CRIMP-F")
    k1 = u.device("K1", "DEMO-LAMP-24")
    fr.series(x7[1], k1["1"], wire=(BK, 0.5), node="Q1_AUX_A")
    fr.series(x7[2], k1["2"], wire=(BK, 0.5))
    return Io(x7)


board = fr.unit("demo-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")(_board)


class Open(NamedTuple):
    pass


def _built(*, cable: bool):
    @fr.unit("demo-two", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def two(u) -> Open:
        a, b = u.add(board, "U1"), u.add(board, "U2")
        if cable:
            w = u.cable("W1", "DEMO-CBL-4G1.5", length_m=1)
            w.core(1, a.X7[1], b.X7[1])
            w.core(2, a.X7[2], b.X7[2])
        return Open()

    d = fr.design("demo_parts")
    d.add(two, "C1", location=None)
    result = fr.build(d, unit_document("demo-two"))
    if not cable:
        expect_codes(result, "BOUNDARY_UNCONNECTED")
    return result.model


def _ends(model):
    named = [n for n in nodes(model).values() if n.name == "Q1_AUX_A"]
    return named, [n.ports[0] for n in named]


def test_the_same_net_name_on_two_boards_with_no_conductor_between_them_stays_two_nets() -> None:
    model = _built(cable=False)
    named, ends = _ends(model)
    assert len(named) == 2
    assert all(len(n.ports) == 2 for n in named)
    assert net_of(model, ends[0]) != net_of(model, ends[1])


def test_a_cable_core_between_the_boards_makes_one_physical_net() -> None:
    model = _built(cable=True)
    named, ends = _ends(model)
    assert len(named) == 2
    assert net_of(model, ends[0]) == net_of(model, ends[1])
