"""The reference marker is a library symbol the layer measures; fransys_el sets no box."""

import re
from pathlib import Path

import fransys_el
from fransys_el.placement_views import MARKER, marker_boxes

from electrical_symbols import LIBRARY, MARKER_SLOT, MARKER_TURNED
from fransys_layout.symbols import fitted_marker_views, library_symbol, marker_views

_SRC = Path(fransys_el.__file__).parent


def test_the_plain_marker_box_is_the_layers_measure_of_the_library_symbol() -> None:
    got = marker_boxes(LIBRARY)
    flag = marker_views(library_symbol(LIBRARY, MARKER), LIBRARY)
    assert {o: got[o] for o in ("R0", "R180", "MR0", "MR180")} == {o: flag[o] for o in got if o in ("R0", "R180", "MR0", "MR180")}


def test_no_marker_or_keepout_literal_in_fransys_el_source() -> None:
    hits = [
        f"{path.name}:{n}"
        for path in sorted(_SRC.glob("*.py"))
        for n, line in enumerate(path.read_text().splitlines(), 1)
        if re.search(r"\bmarker\s*=(?!\s*marker_boxes\()|keepout\s*=|Box\(.*keepout", line)
    ]
    assert hits == []


def test_the_marker_box_turned_over_a_pin_is_the_turned_symbols_measure() -> None:
    got = marker_boxes(LIBRARY, "-W1 → -H1 p2:1B 2B 3B")
    turned = fitted_marker_views(library_symbol(LIBRARY, MARKER_TURNED), MARKER_SLOT, "-W1 → -H1 p2:1B 2B 3B", LIBRARY)
    flag = fitted_marker_views(library_symbol(LIBRARY, MARKER), MARKER_SLOT, "-W1 → -H1 p2:1B 2B 3B", LIBRARY)
    assert {o: got[o] for o in ("R90", "MR270")} == dict.fromkeys(("R90", "MR270"), turned["R0"])
    assert {o: got[o] for o in ("R270", "MR90")} == dict.fromkeys(("R270", "MR90"), turned["R180"])
    assert {o: got[o] for o in ("R0", "MR180")} == {o: flag[o] for o in ("R0", "MR180")}
