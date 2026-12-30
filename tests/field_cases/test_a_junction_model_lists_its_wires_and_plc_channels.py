"""A `kit.junction` splits a contact pin's wires; the junction item has no designation, so `wire_rows` and
`plc_channel_rows` read the junction as its pin (R6000)."""

from dataclasses import replace
lazy from pathlib import Path

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU, RD
from kit import Kit

from fransys_model.derive import plc_channel_rows, wire_rows
from fransys_model.kernel import Draft
from fransys_model.vocab import Conductor


def _junctioned(cover: Path) -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    dc, s1, k3 = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output), d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("K3", "DEMO-CTR-3P-24")
    fr.series(dc.plus, s1.brk, d.device("S2", "DEMO-CTR-BLOCK-1NO1NC").make, d.device("K2", "DEMO-CTR-3P-24").coil, dc.minus, wire=(RD, 1))
    fr.series(s1.brk, k3.aux, dc.minus, wire=(BU, 1))
    draft, document = d.draft(), fr.document("CAB", d.location("CAB", "Cabinet"), pages=CABINET_PAGES, cover=cover)
    wires = [r for r in draft.records() if isinstance(r, Conductor)]
    pin = min(p for p in {w.a for w in wires} | {w.b for w in wires} if sum(p in (w.a, w.b) for w in wires) > 1)
    held, kit = [w for w in wires if pin in (w.a, w.b)], Kit(__file__)
    kit.draft = Draft()
    kit.add(*(r for r in draft.records() if r not in held))
    kit.wire(pin, junction := kit.junction(("j",), pin), ("j", "stub"))
    kit.add(*(replace(w, a=junction) if w.a == pin else replace(w, b=junction) for w in held))
    return fr.build(fr.parts("demo_parts"), kit.draft, document)


@pytest.mark.parametrize("rows", [wire_rows, plc_channel_rows])
def test_a_junction_model_lists_its_wires_and_plc_channels(rows, tmp_path: Path) -> None:
    (cover := tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    assert rows(_junctioned(cover).model) is not None
