"""Field case: a marker prints one line for each place its net continues, not one per end.
The bug: a relay's marker printed the contactor's cell three times ("#1-2A", "#1-2A", "#1-2A").
Fixed by model-0137 and model-0139, identical targets count once, in target_lines."""

import fransys as fr
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BU

from fransys_model.derive.designation import port_designation
from fransys_model.derive.drawing_text import marker_text
from fransys_model.layout import LinkMarker, layout_of


def _texts() -> dict[str, list[str]]:
    """Each marker's printed lines by its port's designation."""
    d = fc_design("Marker", place="CAB", date="2026-10-02")
    _cabinet = d.location("CAB", "Cabinet")
    with d.function("G", "Group"):
        k1 = d.device("K1", "DEMO-CTR-3P-24")
        k2, k3 = (d.device(tag, "DEMO-RLY-2CO-24") for tag in ("K2", "K3"))
        # layout-0218: unwired, K1's coil and aux draw nothing; one wire draws both
        fr.series(k1.coil["A1"], k1.aux["13"], wire=(BU, 0.5))
    fr.series(k1.aux["14"], k2.coil["A1"], wire=(BU, 0.5))
    fr.series(k1.coil["A2"], k3.coil["A1"], wire=(BU, 0.5))
    ends = [k1.main[pin] for pin in "135"] + [k2.coil["A2"], k3.coil["A2"]]
    star = d.terminal_strip("X1", "DEMO-TB-2.5").run(
        "P", len(ends), bridged=True
    )  # a pole pin takes two conductors: the star runs through one bridged run
    fr.series(ends[0], star[1].outer, wire=(BU, 0.5))
    for n, end in enumerate(ends[1:], 2):
        fr.series(star[n].inner, end, wire=(BU, 0.5))
    model = fr.build(d, cabinet_document(_cabinet)).model
    return {port_designation(model, m.port): marker_text(model, m).split("\n") for m in layout_of(model, LinkMarker).values()}


def test_three_ends_in_one_cell_give_one_marker_line() -> None:
    texts = _texts()
    assert "-K3:A2" in texts, f"no marker is drawn for -K3:A2: the net fits one page and is drawn as wires (have {sorted(texts)})"
    # layout-0218: the drawn K1 coil takes a cell of its own: one more place
    assert texts["-K3:A2"] == ["#1-2A +2"]  # C2: the first place and two more distinct ones
    assert all(len(lines) == len(set(lines)) for lines in texts.values())
