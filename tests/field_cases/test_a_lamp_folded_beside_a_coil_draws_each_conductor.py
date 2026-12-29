"""Field case: a lamp folded beside a coil on a board with a page break before its header.
The bug: the cut counted the lamp's join wire and the router did not, so one conductor had no wire and no marker and the set was refused.
Fixed by R6857 (one function gives the pins a join wire ties); R6976: a reference keeps off that wire."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
from _model_build_cover import CABINET_PAGES

if TYPE_CHECKING:
    from pathlib import Path


class _NoPins(NamedTuple):
    pass


def _board(u: Any) -> _NoPins:
    with u.group("H0", "Header") as header:
        j3 = u.device("J3", "DEMO-HSG-4M", interface=True)
    with u.group("G0", "Coil"):
        k0 = u.device("K0", "DEMO-RLY-2CO-24")
        l0 = u.device("L0", "DEMO-LAMP-24")
    with u.group("G1", "Contact"):
        f1 = u.device("F1", "DEMO-FUSE-HOLDER-PCB")
        k1 = u.device("K1", "DEMO-RLY-2CO-24")
        l1 = u.device("L1", "DEMO-LAMP-24")
    fr.series(l0.lamp[2], f1.element[2])
    fr.series(j3.x1[1], l0.lamp[2])
    fr.series(k0.coil.A2, j3.x1[1])
    fr.series(k1.co_1[11], l0.lamp[1])
    fr.series(k1.co_1[11], l1.lamp[1])
    fr.series(k0.coil.A1, l1.lamp[1])
    fr.series(k1.co_1[14], f1.element[1])
    fr.series(k1.co_1[14], l1.lamp[2])
    fr.layout.sheet(header)
    return _NoPins()


def test_a_lamp_folded_beside_a_coil_draws_each_conductor(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    top = d.add(fr.unit("demo-fold-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(_board), "U1")
    (cover := tmp_path / "cover.md").write_text("# Board\n", encoding="utf-8")

    built = fr.build(d, fr.document("top", top, pages=CABINET_PAGES, cover=cover))

    assert {f.code for f in built.findings} & {"CONNECTION_NOT_ACCOUNTED", "DRAWN_READ_INCOMPLETE", "WIRE_OVER_REFERENCE"} == set()
