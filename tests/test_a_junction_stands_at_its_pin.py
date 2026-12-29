"""A junction stands at its `at` pin (designer R5986, WM-JUNCTION-P2A): splitting a pin's wires at one changes no drawing and no reader."""

from dataclasses import replace
lazy from pathlib import Path

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU, RD
from kit import Kit

from fransys_model.derive import designation_list, drawn_groups, far_pins, overview_graph, schematic_functions
from fransys_model.derive.block_diagram import diagram_facts
from fransys_model.kernel import Draft
from fransys_model.vocab import Conductor


def _built(split: int | None, cover: Path) -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    dc, s1, k3 = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output), d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("K3", "DEMO-CTR-3P-24")
    fr.series(dc.plus, s1.brk, d.device("S2", "DEMO-CTR-BLOCK-1NO1NC").make, d.device("K2", "DEMO-CTR-3P-24").coil, dc.minus, wire=(RD, 1))
    fr.series(s1.brk, k3.aux, dc.minus, wire=(BU, 1))
    draft, document = d.draft(), fr.document("CAB", d.location("CAB", "Cabinet"), pages=CABINET_PAGES, cover=cover)
    if split is not None:  # the wires of the n-th pin with two wires leave a `kit.junction` there
        wires = [r for r in draft.records() if isinstance(r, Conductor)]
        pin = sorted(p for p in {w.a for w in wires} | {w.b for w in wires} if sum(p in (w.a, w.b) for w in wires) > 1)[split]
        held, kit = [w for w in wires if pin in (w.a, w.b)], Kit(__file__)
        kit.draft = Draft()
        kit.add(*(r for r in draft.records() if r not in held))
        kit.wire(pin, junction := kit.junction(("j",), pin), ("j", "stub"))
        kit.add(*(replace(w, a=junction) if w.a == pin else replace(w, b=junction) for w in held))
        draft = kit.draft
    return fr.build(fr.parts("demo_parts"), draft, document)


@pytest.mark.parametrize("split", [0, 1])  # the design's two pins with two wires: a contact and the supply's 0 V
def test_a_junction_draws_and_reads_as_its_pin(split: int, tmp_path: Path) -> None:
    """Breaks if a junction draws a box, a stub or a wire of its own, or a reader of the drawn wires sees its terminal."""
    (cover := tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    plain, junctioned = _built(None, cover), _built(split, cover)
    assert (len(plain.drawings), junctioned.drawings, [f.code for f in junctioned.findings]) == (1, plain.drawings, [f.code for f in plain.findings])
    near = sorted({p for g in drawn_groups(plain.model) for p in g})
    for reader in (drawn_groups, schematic_functions, designation_list, overview_graph, lambda m: (far_pins(m, near), diagram_facts(m, None))):
        assert reader(junctioned.model) == reader(plain.model)
