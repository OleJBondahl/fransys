"""Field case: two relay contacts in parallel drive a coil and an output, one contact a page before the rest.
The net drew two reference pairs between the same two pieces: its trunk arrows and a tag beside them (R6731).
The tag comes from a fan leg that stands on the node of one of the fan's drivers (`split_conflict_ends`, R418)."""

from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import fransys as fr
from _model_build_cover import CABINET_PAGES

from fransys_model.layout import LinkMarker, layout_of

if TYPE_CHECKING:
    from typing import Any

_COVER = Path(__file__).parents[1] / "_model_build_cover.md"


class _Ports(NamedTuple):
    pass


@fr.unit("demo-or", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Demo", number="D-1")
def _board(u: Any) -> _Ports:
    pcb = u.device("A1", "DEMO-PCB-IO")
    with u.group("P1", "One"):
        x1 = u.device("X1", "DEMO-CONN-4P", parent=pcb)
        k2 = u.device("K2", "DEMO-RLY-2CO-24", parent=pcb)
        fr.series(x1.x1[1], k2.co_1[11], wire=fr.BUSBAR)
    with u.group("P2", "Two") as second:
        x2 = u.device("X2", "DEMO-CONN-4P", parent=pcb)
        k1 = u.device("K1", "DEMO-RLY-2CO-24", parent=pcb)
        k3 = u.device("K3", "DEMO-RLY-2CO-24", parent=pcb)
        x3 = u.device("X3", "DEMO-CONN-4P", parent=pcb)
        fr.series(k1.coil.A2, x2.x1[2], wire=fr.BUSBAR)
        fr.series(x2.x1[3], k3.co_1[11], wire=fr.BUSBAR)
    for one, other in ((k2.co_1[14], k1.coil.A1), (k1.coil.A1, k3.co_1[14]), (k3.co_1[14], x3.x1[1])):
        fr.series(one, other, wire=fr.BUSBAR, node="OUT")  # either contact drives the coil and the output
    fr.layout.sheet(second)
    return _Ports()


def _built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(_board, "U1")
    return fr.build(d, fr.document("demo-or", "demo-or", pages=CABINET_PAGES, cover=_COVER))


def test_the_two_pieces_of_the_net_are_joined_by_one_reference_pair() -> None:
    built = _built()
    codes = {f.code for f in fr.check(built)}
    assert not codes & {"CONNECTION_NOT_DRAWN", "CONNECTION_NOT_ACCOUNTED", "PLACEMENT_PROBLEM"}
    markers = list(layout_of(built.model, LinkMarker).values())
    assert len(markers) == 2, f"{len(markers)} reference ends for one break between two pages"
