"""Field case: a 16-channel input module whose wired contacts come interleaved in groups, or fanned from one connector (R11).
The bug: the box ordered a wired pin by its partners' x, so the interleaved shape printed 1 3 2 5 4 6 and the fan printed 2 3 4 5 6 1.
Fixed by layout-0264 (pins follow marking order) and BT-3 (BOX-SIDES: pin k of the foot edge stands under pin k of the head edge)."""

from itertools import combinations, pairwise
from typing import Any

import fransys as fr
import pytest
from _drawn_facts import symbol_subjects
from _drawn_pages import drawn_pages
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import BU

from fransys_model.derive import page_title
from fransys_model.layout import Page, layout_of
from fransys_model.vocab.tables import functions, items

WIRE = (BU, 0.5)
INTERLEAVED = {"A": (1, 4), "B": (2, 5), "C": (3, 6)}


@folded
def _result(shape: str):
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G1", "PLC inputs"):
        module = d.device("K1", "DEMO-PLC-DI-16")
    source = d.device("A1", "DEMO-CTRL-8")
    if shape == "interleaved":
        for group, channels in INTERLEAVED.items():
            with d.group(group, f"Group {group}"):
                for n in channels:
                    contactor = d.device(f"Q{n}", "DEMO-CTR-3P-NC")
                    fr.series(source.X1[str(n)], contactor.aux["14"], wire=WIRE)
                    fr.series(contactor.aux["13"], getattr(module, f"di_{n}")[str(n)], wire=WIRE)
    else:
        for n in range(1, 7):
            with d.group(f"B{n}", f"Block {n}"):
                contact = d.device(f"S{n}", "DEMO-BLOCK-1NO")
                fr.series(source.X1[str(n)], contact.make["13"], wire=WIRE)
                fr.series(contact.make["14"], getattr(module, f"di_{n}")[str(n)], wire=WIRE)
    return fr.build(d, unit_document(cab))


def _built(shape: str):
    return _result(shape).model


def _box_pins(model) -> tuple[Any, ...]:
    """The card's symbol and each channel's (pin x, side of the box: `n` or `s`)."""
    (card,) = (i.tag.text for i in items(model).values() if i.tag is not None and i.tag.text == "K1")
    (box,) = (one for one in symbol_subjects(model) if one.key == "generic-box" and one.tag == card)
    pins = {int(name.split("_")[1].split(".")[0]): (box.x + at, dict(box.sides)[name]) for name, at in dict(box.offsets).items()}
    return box, pins


def _contacts(model, name: str) -> dict[Any, Any]:
    """Each wired contact's symbol, keyed by the channel its tag carries."""
    named = {f.id: f.name for f in functions(model).values()}
    return {int(one.tag[1:]): one for one in symbol_subjects(model) if named.get(one.function) == name}


def _page_crossings(model) -> int:
    """Wire-over-wire crossings, page by page: a horizontal and a vertical run crossing."""
    by_page = {page: [list(pairwise(wire.points)) for wire in drawing.wires] for page, drawing in drawn_pages(model).items()}
    return sum(_cross(s, t) or _cross(t, s) for wires in by_page.values() for one, two in combinations(wires, 2) for s in one for t in two)


def _cross(a: tuple[tuple[float, float], tuple[float, float]], b: tuple[tuple[float, float], tuple[float, float]]) -> bool:
    (ax0, ay0), (ax1, ay1) = a
    (bx0, by0), (bx1, by1) = b
    if ay0 != ay1 or bx0 != bx1:
        return False
    return min(ax0, ax1) < bx0 < max(ax0, ax1) and min(by0, by1) < ay0 < max(by0, by1)


def _each_side_in_order(pins: dict[int, Any]) -> None:
    for side in {y for _, y in pins.values()}:
        row = [n for n in sorted(pins) if pins[n][1] == side]
        assert sorted(row, key=lambda n: pins[n][0]) == row, side
        assert len({pins[n][0] for n in row}) == len(row), side


def _assert_pin_over_pin(pins: dict[int, Any]) -> None:
    """Each edge in marking order; channel k on the head edge and channel k + 3 on the foot edge share one pin x (BOX-SIDES)."""
    _each_side_in_order(pins)
    assert {pins[n][1] for n in (1, 2, 3)} == {"n"}
    assert {pins[n][1] for n in (4, 5, 6)} == {"s"}
    assert [pins[n][0] for n in (1, 2, 3)] == [pins[n + 3][0] for n in (1, 2, 3)]


@pytest.mark.rule("BOX-SIDES")
@pytest.mark.parametrize("shape", ["interleaved", "fan"])
def test_a_cards_foot_pins_stand_under_its_head_pins_in_both_shapes(shape: str) -> None:
    _assert_pin_over_pin(_box_pins(_built(shape))[1])


def test_interleaved_groups_hang_six_straight_drops_under_pins_in_order() -> None:
    model = _built("interleaved")
    box, pins = _box_pins(model)
    _each_side_in_order(pins)
    _assert_pin_over_pin(pins)
    contacts = _contacts(model, "aux")
    assert sorted(contacts) == list(range(1, 7))
    for n, contact in contacts.items():
        assert contact.page == box.page, n
        assert contact.x == pins[n][0], n  # a contact's origin stands on its port axis: a drop


def test_the_interleaved_build_has_no_half_connected_function_and_no_wire_over_a_net() -> None:
    """FLOW-DOWN: every chain faces its box, so no column runs a wire over its own contact's wire (R926, R927)."""
    codes = {f.code for f in _result("interleaved").findings}
    assert codes.isdisjoint({"FUNCTION_HALF_CONNECTED", "DRAWING_SHORTS_NODES", "WIRE_MEETS_NODE"})


def test_the_fan_columns_stand_in_pin_order_and_cross_no_more_than_before_the_pins_moved() -> None:
    """Acceptance R11-COLUMNS: S1 sorted after S6 (its column took the card's group); 17 crossed."""
    model = _built("fan")
    contacts = _contacts(model, "make")
    assert sorted(contacts, key=lambda n: (contacts[n].x, n)) == [1, 4, 2, 5, 3, 6]
    assert sum(len(d.wires) for d in drawn_pages(model).values()) == 12, "every wire is drawn"
    assert _page_crossings(model) <= 4


@pytest.mark.rule("SERIES-PARALLEL")
def test_a_page_title_names_the_group_of_every_contact_drawn_on_it() -> None:
    """R958: the fan's contacts hang on the card, and their groups still title the page."""
    model = _built("fan")
    (title,) = {page_title(model, page) for page in layout_of(model, Page).values()}
    assert all(f"Block {n}" in title for n in range(1, 7)), title
    assert "PLC inputs" in title, title
