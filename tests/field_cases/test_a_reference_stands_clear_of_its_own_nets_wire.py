"""Field case: a net to a board connector draws as wire past the connector's unwired pins, so no reference stands on a wire."""

from typing import Any, NamedTuple

import fransys as fr

META: dict[str, Any] = {"revision": 1, "interface_version": 1, "date": "2026-01-01", "text": "first issue", "by": "AB"}


class _Plug(NamedTuple):
    XP1: fr.Device


class _Board(NamedTuple):
    J1: fr.Device


def _built(box) -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(fr.unit("demo-cabinet", title="Demo cabinet", number="DEMO-1", **META)(box), "U1")
    return fr.build(d, fr.document("demo-cabinet", "demo-cabinet", pages=(fr.PageKind.SCHEMATIC,)))


def _to_a_board_connector(d: fr.Design) -> _Plug:
    def board(u: fr.Design) -> _Board:
        pcb = u.device("A1", "DEMO-PCB-IO")
        return _Board(u.device("J1", "DEMO-CONN-4P", parent=pcb, interface=True))

    j1 = d.add(fr.unit("demo-board", title="Demo board", number="DEMO-2", **META)(board), "A1").J1
    plug = d.device("XP1", "DEMO-PLUG-8", interface=True)
    fuses = d.terminal_strip("TS2", "DEMO-TB-FUSE-2.5").run("F", 2)
    fr.series(fuses[1].outer, plug.x1[6])
    fr.series(fuses[1].inner, plug.x1[8])
    fr.series(j1.x1[2], fuses[1].outer)
    fr.series(j1.x1[2], fuses[2].inner)
    return _Plug(plug)


def _codes(result: fr.BuildResult) -> list[str]:
    return [str(f.code) for f in fr.check(result)]


def test_a_design_with_a_wired_board_connector_draws_every_wire_and_no_reference_on_one() -> None:
    codes = _codes(_built(_to_a_board_connector))
    assert "WIRE_AS_REFERENCE" not in codes
    assert "WIRE_OVER_REFERENCE" not in codes
