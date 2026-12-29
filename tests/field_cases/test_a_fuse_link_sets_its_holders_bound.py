"""Field case: a fuse holder with a replaceable 4 A link feeds a 2 A switch on a branch of a 186 A source.
The bug: the holder stated no current, so its protection bounded nothing and the 2 A switch was never compared with 4 A.
Fixed by model-0151, the link is an accessory of the holder (parent=) and its rating bounds the holder's protection."""

from typing import Any

import fransys as fr

from fransys_model.derive import designation_list, item_designation


def _build() -> tuple[fr.BuildResult, Any]:
    """G1 through the holder F1 (link 4 A) to two external terminals."""
    d = fr.design("demo_parts")
    g1 = d.device("G1", "DEMO-STRING-864V")
    f1 = d.device("F1", "DEMO-FUSE-HOLDER-PCB")
    link = d.device(None, "DEMO-FUSE-LINK-4A-T", name="link", parent=f1)
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 1, external=True)
    x2 = d.terminal_strip("X2", "DEMO-TB-2.5", 1, external=True)
    dc = d.dc_supply("HV", g1.string)
    fr.series(dc.plus.pin, f1.element[1], wire=("BK", 1.5))
    fr.series(f1.element[2], x1[1].inner, wire=("BK", 1.5))
    fr.series(dc.minus.pin, x2[1].inner, wire=("BK", 1.5))
    return fr.build(d), link


def test_the_link_prints_its_holders_designation_and_has_no_row() -> None:
    result, link = _build()
    assert item_designation(result.model, link.id) == "F1"
    assert link.id not in {row.item for row in designation_list(result.model)}
