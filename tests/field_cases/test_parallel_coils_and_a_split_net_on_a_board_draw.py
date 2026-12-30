"""BOARD-LINKS-CYCLE: parallel coils between two header pins, and a named net wired in two pieces, on a board.
Bug: YCycleError (a flipped column levelled by its head pin) and a stub refusal (a wired board net taken as a trace)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from fransys.colours import BK

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


class _Coils(NamedTuple):
    X1: fr.Device


class _Out(NamedTuple):
    X1: fr.Device
    X2: fr.Device
    X3: fr.Device


def _lost(build: Callable[..., tuple[fr.Device, ...]], tmp_path: Path) -> list[str]:
    unit = fr.unit("coil-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Board", number="S-7")
    d = fr.design("demo_parts")
    d.unused(*d.add(unit(build), "B1"))
    cover = tmp_path / "cover.md"
    cover.write_text("# Board\n", encoding="utf-8")
    result = fr.build(d, fr.document("coil-board", "coil-board", pages=CABINET_PAGES, cover=cover))
    lost = {"PLACEMENT_PROBLEM", "CONNECTION_NOT_DRAWN", "CONNECTION_NOT_ACCOUNTED"}
    return [f.message for f in fr.check(result) if f.code in lost]


@pytest.mark.parametrize("wire", [fr.BUSBAR, (BK, 1)], ids=["links", "wires"])
def test_parallel_coils_between_two_pins_of_one_header_lay_out(wire: Any, tmp_path: Path) -> None:
    def board(d):
        d.layout.profile(hide_unused_pins=True)
        host = d.device(None, "DEMO-PCB-IO", name="board")
        x1 = d.device("X1", "DEMO-CONN-4P", parent=host, interface=True)
        coils = [d.device(f"K{n}", "DEMO-RLY-2CO-24", parent=host).coil for n in range(11, 14)]
        fr.series(x1.x1[3], *(c.A1 for c in coils), wire=wire)
        fr.series(x1.x1[4], *(c.A2 for c in coils), wire=wire)
        return _Coils(x1)

    assert _lost(board, tmp_path) == []


def test_a_board_net_wired_in_two_pieces_draws_its_references(tmp_path: Path) -> None:
    def board(d):
        host = d.device(None, "DEMO-PCB-IO", name="board")
        with d.group("G1", "Lamp"):
            x1 = d.device("X1", "DEMO-CONN-4P", parent=host, interface=True)
            h1 = d.device("H1", "DEMO-LAMP-24", parent=host)
        with d.group("G2", "Coil") as g2:
            x2 = d.device("X2", "DEMO-CONN-4P", parent=host, interface=True)
            k2 = d.device("K2", "DEMO-RLY-2CO-24", parent=host)
        with d.group("G3", "Switch") as g3:
            x3 = d.device("X3", "DEMO-CONN-4P", parent=host, interface=True)
            k3 = d.device("K3", "DEMO-RLY-2CO-24", parent=host)
        for pins in ((k3.co_1[11], x3.x1[4]), (h1.lamp[1], k2.coil.A1)):
            fr.series(*pins, wire=fr.BUSBAR, node="FEED")
        for pins in ((x1.x1[4], k2.coil.A2), (k3.co_1[14], h1.lamp[2]), (h1.lamp[2], k2.co_1[11])):
            fr.series(*pins, wire=fr.BUSBAR)
        fr.layout.sheet(g2)
        fr.layout.sheet(g3)
        return _Out(x1, x2, x3)

    assert _lost(board, tmp_path) == []


def test_a_board_net_in_two_whole_pieces_loses_no_connection(tmp_path: Path) -> None:
    def board(d):
        host = d.device(None, "DEMO-PCB-IO", name="board")
        x1, x2, x3 = (d.device(f"X{n}", "DEMO-CONN-4P", parent=host, interface=True) for n in (1, 2, 3))
        for header, n in ((x1, "K1"), (x2, "K2")):
            coil = d.device(n, "DEMO-RLY-2CO-24", parent=host).coil
            fr.series(header.x1[3], coil.A1, wire=fr.BUSBAR, node="FEED")
        return _Out(x1, x2, x3)

    assert _lost(board, tmp_path) == []
