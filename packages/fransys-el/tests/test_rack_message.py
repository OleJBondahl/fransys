"""A card under a board part is refused, and the refusal names `d.rack` (R5524 RACK-MESSAGE; model-0040)."""

from typing import TYPE_CHECKING

import fransys as fr
from _expected_codes import expect_codes
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU

if TYPE_CHECKING:
    from pathlib import Path


def _problems(tmp_path: Path, *, rack_is_d_rack: bool) -> list[fr.Finding]:
    d = fr.design("demo_parts", location="C1")
    cab = d.location("C1", "Cabinet")
    rack = d.rack("R1") if rack_is_d_rack else d.device("R1", "DEMO-PCB-IO")
    card = d.device("KE1", "DEMO-PLC-DO-2", parent=rack, position=1)
    relay = d.device("K1", "DEMO-RLY-2CO-24")
    fr.series(card.do_1[1], relay.coil.A1, wire=(BU, 0.5))
    fr.series(card.do_2[2], relay.coil.A2, wire=(BU, 0.5))
    cover = tmp_path / "cover.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    result = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=cover))
    if not rack_is_d_rack:
        expect_codes(result, "PLACEMENT_PROBLEM")
    return [f for f in fr.check(result) if f.code == "PLACEMENT_PROBLEM"]


def test_the_refusal_message_names_d_rack(tmp_path: Path) -> None:
    (found,) = _problems(tmp_path, rack_is_d_rack=False)
    assert "d.rack" in found.message


def test_the_same_card_under_d_rack_is_not_refused(tmp_path: Path) -> None:
    assert _problems(tmp_path, rack_is_d_rack=True) == []
