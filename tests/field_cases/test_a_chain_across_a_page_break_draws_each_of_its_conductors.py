"""Field case: a coil pin in a chain of three wires over one page break.
The bug: the tag stood at another pin of the net, so one wire was not drawn, with no finding. Fixed by R6557: a tag pair is one conductor."""

from __future__ import annotations

from typing import TYPE_CHECKING

import fransys as fr
from _core_solves import caught_solves
from _model_build_cover import CABINET_PAGES

if TYPE_CHECKING:
    from pathlib import Path

#: The three conductors, each a pair of (device, pin); `out` is the coil pin A2.
_WIRES = ((("A2", "M"), ("K3", "out")), (("K3", "out"), ("A1", "M")), (("A1", "M"), ("A4", "M")))


def _joined(layout):
    """Each set of pins one reference names or one page's ink joins."""
    for ref in layout.references:
        yield {(e.pin.sym.split()[0], e.pin.pin) for e in ref.ends if e.pin}
    for page in layout.placement.pages:
        ink: list[set[tuple[int, int]]] = []
        for wire in (w for pr in layout.routes.pages if pr.page == page.page for w in pr.wires):
            points = set(wire.points).union(*(i for i in ink if i & set(wire.points)))
            ink = [i for i in ink if not i & points] + [points]
        yield from ({(p.sym.split()[0], q.pin) for p in page.placed for q in p.pin_xy if (q.x, q.y) in i} for i in ink)


def test_a_chain_across_a_page_break_draws_each_of_its_conductors(tmp_path: Path) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("A", "Supply"):
        a1 = d.device("A1", None, terminals=("P", "M"), external=True)
    with d.group("K", "Relay"):
        k3 = d.device("K3", "DEMO-RLY-2CO-24")
    with d.group("B", "Far box") as second:
        a2 = d.device("A2", None, terminals=("P", "M"), external=True)
    with d.group("C", "Next box"):
        a4 = d.device("A4", None, terminals=("P", "M"), external=True)
    with d.group("W", "Wiring"):
        fr.series(a2.M, k3.coil.A2)
        fr.series(k3.coil.A2, a1.M)
        fr.series(a1.M, a4.M)
        fr.series(a1.P, k3.coil.A1)
    fr.layout.sheet(second)
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    document = fr.document("cab", cab, pages=CABINET_PAGES, cover=cover)

    built, caught = caught_solves(lambda: fr.build(d, document))

    drawn = [pins for _, _, layout in caught for pins in _joined(layout)]
    assert [w for w in _WIRES if not any(set(w) <= pins for pins in drawn)] == []
    # one is left at A1:M, where the tag and the wire share the pin; the coil's reference turns off its wire (R7523)
    assert [str(f.code) for f in fr.check(built)].count("WIRE_OVER_REFERENCE") <= 1
