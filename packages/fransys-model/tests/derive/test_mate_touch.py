"""MATE-TOUCHING facts: a mated pin of a unit below touches, and a mate end is no wire."""

from typing import NamedTuple

import fransys as fr
from _factory import built

from fransys_model.derive import function_ports, hangs_on, port_function, touching_pairs
from fransys_model.vocab.tables import functions, items, terminals


class _One(NamedTuple):
    X: fr.Device


def _unit(name: str, body) -> fr.UnitDef[_One]:
    return fr.unit(f"demo-mate-facts-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(body)


def _board(u: fr.Design) -> _One:
    return _One(u.device("J1", "DEMO-CONN-4P", interface=True))


def _box(u: fr.Design) -> _One:
    plug = u.device("X1", "DEMO-HSG-4F")
    fr.mate(plug, u.add(_unit("board", _board), "U1").X)
    return _One(plug)


def test_the_outer_pin_comes_first_for_a_board_below_and_a_mate_end_hangs_no_box() -> None:
    d = fr.design("demo_parts")
    d.add(_unit("box", _box), "JB")
    model = built(d).model
    of = {tag.text: f.id for f in functions(model).values() if (tag := items(model)[f.item].tag) is not None}
    pairs = touching_pairs(model)
    assert len(pairs) == 4
    assert {port_function(model, outer) for outer, _ in pairs} == {of["X1"]}
    assert {port_function(model, inner) for _, inner in pairs} == {of["J1"]}
    one = [p for p in function_ports(model, of["X1"]) if terminals(model)[p].name == "1"]
    assert hangs_on(model, one) is None  # J1 is a mate end, not a wire
