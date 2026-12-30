"""Field case: three comms modules chained connector to connector, the last with a loop-back jumper on two unused outputs.
The bug (KI-398): the jumper unchains all three, so the two modules it never touches stand in no column.
Open: the repro of the rows gap_flip.toml lists."""

from itertools import pairwise
from typing import Any

import fransys as fr
import pytest
from _drawn_facts import symbol_subjects
from _model_build_cover import unit_document


def _design(*, jumper: bool) -> tuple[fr.Design, Any]:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("CH", "Chain"):
        mods = [d.device(f"D{i}", "DEMO-MODULE-2P-COM4") for i in range(1, 4)]
    for a, b in pairwise(mods):
        for pin in "1234":
            fr.series(getattr(a.OUT, pin), getattr(b.IN, pin), wire=fr.BUSBAR)
    if jumper:
        fr.series(getattr(mods[-1].OUT, "1"), getattr(mods[-1].OUT, "2"), wire=fr.BUSBAR)
    return d, unit_document(cab)


@pytest.mark.parametrize("jumper", [False, True], ids=["plain", "jumper"])
def test_the_first_two_modules_stand_one_above_the_other(*, jumper: bool) -> None:
    drawn = {s.tag: s for s in symbol_subjects(fr.build(*_design(jumper=jumper)).model)}

    upper, lower = drawn["D1"], drawn["D2"]
    assert lower.page == upper.page
    assert abs(lower.x - upper.x) < upper.outline.w  # their boxes overlap across
    assert lower.y > upper.y
