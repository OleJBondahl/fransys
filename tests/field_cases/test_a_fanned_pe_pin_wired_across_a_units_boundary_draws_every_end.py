"""Field case: a design-level box's PE pin is wired to a unit's boundary box and, by two more cores, to two other design-level boxes.
The PE net is wired (R3699), never a PE symbol: the plant set wires A6:PE to the unit's pin cell, the box set stubs it (R6179).
KI-1411 held CONNECTION_NOT_DRAWN 2 here."""

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
from _drawn_pages import drawn_pages, markers_in, ref_texts
from _model_build_cover import CABINET_PAGES
from fransys.colours import GNYE

from fransys_model.derive import power_ends_split, stands
from fransys_model.derive.designation import port_designation

if TYPE_CHECKING:
    from pathlib import Path


class _Io(NamedTuple):
    pe: Any


@fr.unit("demo-pe-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Box", number="PB-1")
def _box(u: Any) -> _Io:
    earth = u.device("E1", None, external=True, interface=True, terminals=("1",))
    fr.earth(earth[1])
    return _Io(earth)


def test_a_fanned_pe_pin_wired_to_a_units_boundary_pin_draws_both_ends(tmp_path: Path) -> None:
    """KI-1411: no conductor end of the one PE net is left undrawn."""
    d = fr.design("demo_parts", location="PLANT")
    plant = d.location("PLANT", "Plant room")
    box = d.add(_box, "U1", location=None)
    fan = [d.device(tag, None, external=True, terminals=("L", "PE")) for tag in ("A6", "A4")]
    d.cable("W1", "DEMO-CBL-4G1.5", length_m=5, external=True).core(GNYE, box.pe[1], fan[0].PE)
    d.cable("W2", "DEMO-CBL-4G1.5", length_m=5, external=True).core(GNYE, fan[0].PE, fan[1].PE)
    fr.earth(box.pe[1], fan[0].PE, fan[1].PE)
    for name in ("box", "plant"):
        (tmp_path / f"{name}.md").write_text("# Cover\n", encoding="utf-8")
    preset = CABINET_PAGES
    result = fr.build(
        d,
        fr.document("demo-pe-box", "demo-pe-box", pages=preset, cover=tmp_path / "box.md"),
        fr.document("plant", plant, pages=preset, cover=tmp_path / "plant.md"),
    )
    assert [f.message for f in fr.check(result) if f.code == "CONNECTION_NOT_DRAWN"] == []
    pages = drawn_pages(result.model)
    ((page, stub),) = [(page, m) for page, drawing in pages.items() for m in markers_in(drawing)]
    assert ref_texts(stub) == ["-W1 ← +PLANT-A6:PE"]  # the box set names the far pin: CND 0 alone passes with nothing drawn
    assert any(w.net == stub.net for other, drawing in pages.items() if other != page for w in drawing.wires)
    assert power_ends_split(result.model) == ()  # every pin ends a conductor, so none stands an earth symbol and no group is split
    assert {port_designation(result.model, p) for p in stands(result.model)}.isdisjoint({"-U1-E1:1", "-A6:PE", "-A4:PE"})
