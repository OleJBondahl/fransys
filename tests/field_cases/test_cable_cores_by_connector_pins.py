"""Field case: two placed units each hand back a 4-pin connector, and a 4-core cable joins them, core n on pin n.
The bug: the container held connector handles but no handle listed its pins, so a loop over pins was impossible (v0.7.0).
Fixed by author-0020 (`fn.terminals`, in the order the connector list prints)."""

from typing import NamedTuple

import fransys as fr

from fransys_model import derive

_CONN = "DEMO-CONN-4P"


class _Io(NamedTuple):
    X1: fr.Fn


@fr.unit("demo-io-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _board(d: fr.Design) -> _Io:
    return _Io(d.device("X1", _CONN, interface=True).x1)


def test_a_loop_over_pins_lands_core_n_on_pin_n_at_both_ends() -> None:
    d = fr.design("demo_parts", location="C1")
    a, b = d.add(_board, "U1"), d.add(_board, "U2")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5", length_m=2)
    for core, (pin_a, pin_b) in enumerate(zip(a.X1.terminals, b.X1.terminals, strict=True), start=1):
        w1.core(core, pin_a, pin_b)
    model = fr.build(d).model
    (cable,) = (i for i, item in derive.items(model).items() if item.tag is not None and item.tag.text == "W1")
    rows = derive.cable_rows(model, cable)
    assert [(r.index, r.end_a_designation, r.end_b_designation) for r in rows] == [(n, f"+C1-U1-X1:{n}", f"+C1-U2-X1:{n}") for n in (1, 2, 3, 4)]
