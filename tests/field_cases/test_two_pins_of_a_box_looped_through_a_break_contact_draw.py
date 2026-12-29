"""Field case: two pins of one box are joined in series across a relay's break contact.
The bug: the contact's column claimed both pins 16 G apart against the box's marking order: no page at all, or crossed pins and a drawn short.
Fixed by leaving such a pin to the card's pitch and a wire (R391)."""

import fransys as fr
import pytest
from _box_stand_case import build
from _drawn_pages import drawn_pages


@pytest.mark.parametrize(
    "pairs",
    [((1, 3),), ((3, 1),), ((1, 2),), ((1, 3), (2, 4)), ((1, 4), (2, 3))],
    ids=["pin between", "pin between, swapped", "against the order", "interleaved", "nested"],
)
def test_the_loop_is_drawn_without_an_error(pairs: tuple[tuple[int, int], ...]) -> None:
    def fill(d: fr.Design) -> None:
        with d.group("G", "Group"):
            j = d.device("J1", "DEMO-CONN-4P")
            k = d.device("K1", "DEMO-RLY-2CO-24")
            for (a, b), contact in zip(pairs, (k.co_1, k.co_2), strict=False):
                fr.series(j.x1[a], contact.brk, j.x1[b])

    result = build(fill)
    assert not [f.code for f in fr.check(result) if f.severity.name == "ERROR"]
    assert drawn_pages(result.model)
