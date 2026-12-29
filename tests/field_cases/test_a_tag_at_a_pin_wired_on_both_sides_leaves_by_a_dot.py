"""Field case: a relay coil wired to a contact beside it, with a far end of both its nets on the next page.
The bug (KI-596): the coil's A1 has no free side, and its tag stood on the pin's own wire.
Fixed by R6537: a reference of any kind at a wired pin with no free side leaves by a dot."""

from typing import TYPE_CHECKING

import fransys as fr
from _model_build_cover import CABINET_PAGES

if TYPE_CHECKING:
    from pathlib import Path

_WIRE = (fr.colours.BU, 0.5)


def test_a_tag_at_a_pin_wired_on_both_sides_stands_off_its_wire(tmp_path: Path) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        k1, k2 = (d.device(f"K{n}", "DEMO-RLY-2CO-24") for n in (1, 2))
        p3 = d.device("P3", "DEMO-LAMP-24")
    with d.group("H", "Far") as far:
        a1 = d.device("A1", None, terminals=("P", "M"), external=True)
    for a, b in ((k1.coil.A1, k2.co_1[11]), (k2.co_1[14], p3.lamp[1]), (p3.lamp[2], k1.coil.A2), (k1.coil.A1, a1.P), (k1.coil.A2, a1.M)):
        fr.series(a, b, wire=_WIRE)
    fr.layout.sheet(far)
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    built = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=cover))
    assert [f.message for f in fr.check(built) if f.code == "WIRE_OVER_REFERENCE"] == []
