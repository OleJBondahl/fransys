"""PIN-PITCH-OWN: both callers of the factory give one box, and its tail is the room of its last pin."""

from types import SimpleNamespace
from typing import Any

import pytest
from fransys_el import placement_pins

from electrical_symbols import GENERIC_BOX_KEY, LIBRARY, drawn_symbol
from fransys_layout.core import Pin


@pytest.mark.rule("PIN-PITCH-OWN")
@pytest.mark.parametrize(("marks", "tail"), [({"a": "-U2-X1:1", "b": "Z"}, 16), ({"a": "1", "b": "-U2-X1:1"}, 40)], ids=["short last", "long last"])
def test_both_callers_give_one_box_and_its_tail_follows_the_last_pin(monkeypatch: pytest.MonkeyPatch, marks: dict[str, str], tail: int) -> None:
    monkeypatch.setattr(placement_pins, "box_marks", lambda _model, _pick: marks)
    monkeypatch.setattr(placement_pins, "box_sides", lambda _model, _kit, _pick, names: ("n",) * len(names))
    env: Any = SimpleNamespace(library=LIBRARY, model=SimpleNamespace(tables={}), kit=None)
    pick: Any = SimpleNamespace(key=GENERIC_BOX_KEY, ports=dict.fromkeys(marks))
    box = placement_pins.box_of(env, pick, tuple(Pin(n, "N", 0, 0, i, 0, 0) for i, n in enumerate(marks)))
    assert box is not None
    assert (box.lead, box.tail) == (16, tail)
    rows = [(n, marks[n]) for n in box.order]
    lead: Any = None  # a box is built over the pick alone
    assert placement_pins.symbol_of(env, lead, pick) == drawn_symbol(GENERIC_BOX_KEY, rows, library=LIBRARY, sides=dict.fromkeys(marks, "n"))
