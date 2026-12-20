"""A cut net's wires reach every device end of the whole net (R418, layout-0378, layout-0634).

Two witnesses: the 24V net of the 16-input panel, whose supply pin hung from the trunk its inputs
drive, and every arrow-cut net of the distribution board with two or more device ends (CUT-JOIN-WITNESS).
"""

from __future__ import annotations

from typing import Any

import pytest

DEVICE_ENDS = {
    ("U1-F21", "out"),
    ("U1-K1", "in"),
    ("U1-S1", "in"),
    ("U1-S5", "in"),
    ("U1-S6", "in"),
    ("U1-DI1", "power.24V"),
}


def _reached(layout: Any, net_id: str) -> set[tuple[str, str]]:
    points = {(pr.page, p) for pr in layout.routes.pages for w in pr.wires if w.net == net_id for p in w.points}
    return {(pl.sym.split()[0], q.pin) for pp in layout.placement.pages for pl in pp.placed for q in pl.pin_xy if (pl.page, (q.x, q.y)) in points}


@pytest.mark.private_input  # reads internal/ (R462)
def test_every_device_end_of_the_card_supply_net_is_wired() -> None:
    from placement_corpus.run import observed

    seen: set[tuple[str, str]] = set()
    unwired: set[tuple[str, str]] = set()
    for problem, _, layout in observed("panel_di16p").caught("solves"):
        for net in problem.nets:  # a drawn net never joins across a strip bridge: each end sits on its own strip point's net
            here = {(p.sym.split()[0], p.pin) for p in net.pins} & DEVICE_ENDS
            seen |= here
            unwired |= here - _reached(layout, net.id)
    assert seen == DEVICE_ENDS
    assert unwired == set()


@pytest.mark.private_input  # reads internal/ (R462)
def test_every_device_end_of_an_arrow_cut_net_is_wired_on_the_distribution_board() -> None:
    from placement_corpus.run import observed

    cut_nets = 0
    unwired: set[tuple[str, str]] = set()
    for problem, _, layout in observed("distribution_board").caught("solves"):  # corpus build: standard/distribution_board
        cut_pins = {(e.pin.sym, e.pin.pin) for r in layout.references if r.kind.value == "arrow" for e in r.ends}
        for net in problem.nets:
            ends = {(p.sym.split()[0], p.pin) for p in net.pins}
            if len({sym for sym, _ in ends}) >= 2 and any((p.sym, p.pin) in cut_pins for p in net.pins):
                cut_nets += 1
                unwired |= ends - _reached(layout, net.id)
    assert cut_nets >= 2
    assert unwired == set()
