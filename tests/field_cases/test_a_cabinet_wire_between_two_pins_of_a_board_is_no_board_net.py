"""A board's netlist holds the wires written in the board's unit; a cabinet wire between two of its pins is no copper (R6854)."""

from typing import NamedTuple

import fransys as fr

from fransys_model.derive import baseline, board_netlist, boards, unit_release, wire_rows
from fransys_model.vocab.tables import units


class Io(NamedTuple):
    X1: fr.Device
    X2: fr.Device


@fr.unit("demo-io-board", revision=1, interface_version=1, date="2026-01-01", text="first release", by="AB")
def _board(d):
    a1 = d.device("A1", "DEMO-PCB-IO")
    x1 = d.device("X1", "DEMO-CONN-2P", parent=a1, interface=True)
    x2 = d.device("X2", "DEMO-CONN-2P", parent=a1, interface=True)
    fr.series(x1.x1[1], x2.x1[1])
    return Io(x1, x2)


class Cab(NamedTuple):
    pass


@fr.unit("demo-cabinet", revision=1, interface_version=1, date="2026-01-01", text="first release", by="AB", title="Demo", number="DC-1")
def _cabinet(c):
    io = c.add(_board, "U1")
    fr.series(io.X1.x1[2], io.X2.x1[2])
    return Cab()


def _model():
    design = fr.design("demo_parts")
    design.add(_cabinet, "U1")
    return fr.build(design).model


def test_a_cabinet_wire_between_two_pins_of_a_board_is_no_board_net() -> None:
    model = _model()
    (board,) = boards(model)
    assert [net.name for net in board_netlist(model, board).nets] == ["Net-(X1-1)"]


def test_a_cabinet_wire_between_two_pins_of_a_board_is_listed_by_the_cabinet() -> None:
    """R7411: the wire list and listing are those of the unit a wire was written in."""
    model = _model()
    ids = {unit_release(model, unit).name: unit for unit in units(model)}
    found = {name: [(r.from_, r.to) for r in wire_rows(model, unit=unit)] for name, unit in ids.items()}
    assert found == {"demo-cabinet": [("-U1-X1:2", "-U1-X2:2")], "demo-io-board": [("-X1:1", "-X2:1")]}
    assert [(c.a, c.b) for c in baseline.listing(model, ids["demo-cabinet"]).conductors] == [("-U1/-X1:2", "-U1/-X2:2")]
