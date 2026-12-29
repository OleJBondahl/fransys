"""Field case: a supply pole feeds a coil and, through it, a contact of another group, split by a page break.
The bug: the tag to the supply pin stood at the contact, the pin nearest the cut, where the model has no wire.
Fixed by R6504: a tag stands first at a pin whose conductor crosses the cut."""

from __future__ import annotations

from typing import TYPE_CHECKING

import fransys as fr
from _core_solves import caught_solves
from _model_build_cover import CABINET_PAGES

if TYPE_CHECKING:
    from pathlib import Path


def test_the_tag_of_the_supply_pin_stands_at_the_coil_it_feeds(tmp_path: Path) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("B0", "Load 1"):
        k = d.device("K1", "DEMO-RLY-2CO-24")
    with d.group("B1", "Load 2"):
        contact = d.device("K2", "DEMO-RLY-2CO-24").co_1
        lamp = d.device("P3", "DEMO-LAMP-24").lamp
        fr.series(contact[14], lamp[1])
    with d.group("S", "Supply") as supply:
        x = d.device("A1", None, terminals=("P", "M"), external=True)
    with d.group("W", "Wiring"):
        fr.series(x.P, k.coil.A1)
        fr.series(k.coil.A1, contact[11])
        fr.series(x.M, k.coil.A2)
        fr.series(k.coil.A2, lamp[2])
    fr.layout.sheet(supply)
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    document = fr.document("cab", cab, pages=CABINET_PAGES, cover=cover)

    _, caught = caught_solves(lambda: fr.build(d, document))

    tags = [{(e.pin.sym.split()[0], e.pin.pin) for e in r.ends if e.pin} for _, _, lay in caught for r in lay.references if r.kind.name == "TAG"]
    assert tags == [{("A1", "P"), ("K1", "in")}]  # `in` is the coil pin A1
