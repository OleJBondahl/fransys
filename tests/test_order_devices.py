"""`fr.layout.order` on devices and functions: the circuits of one group stand in the order given (ORDER-DEVICES)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _dd_core_b import symbols_of
from _expected_codes import expect_codes
from _factory import built
from _model_build_cover import cabinet_document
from fransys.colours import BU


def _design() -> Any:
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Order", number="P-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-28", text="First issue", created="XX")
    return d


def _build(*order: str, back: bool = False) -> Any:
    """A group of two circuits, lamp H1 (with a contact of K1) and button S1 with K1's coil, and `order` of the named ones."""
    d = _design()
    document = cabinet_document(d.location("CAB", "Cabinet"))
    with d.group("G1", "Pumps") as group:
        k, s, h = d.device("K1", "DEMO-RLY-2CO-24"), d.device("S1", "DEMO-PB-NC"), d.device("H1", "DEMO-LAMP-24")
        g1, g2 = d.device("G1", "DEMO-PSU-24"), d.device("G2", "DEMO-PSU-24")
        fr.series(getattr(g1.output, "+"), k.co_1[11], h.lamp[1], wire=(BU, 0.5))
        fr.series(h.lamp[2], getattr(g1.output, "-"), wire=(BU, 0.5))
        fr.series(getattr(g2.output, "+"), s.sw, k.coil, getattr(g2.output, "-"), wire=(BU, 0.5))
    named = {"S1": s, "H1": h, "K1": k, "coil": k.coil, "group": group}
    if order:
        fr.layout.order(*(named[n] for n in order))
    if back:
        fr.layout.order(*(named[n] for n in reversed(order)))
    return built(d, document, builder=("order_devices", order, back), make=lambda: fr.build(d, document))


@pytest.mark.rule("ORDER-DEVICES")
@pytest.mark.parametrize(("first", "then"), [("S1", "H1"), ("coil", "H1")])
def test_the_first_devices_circuits_are_drawn_first(first: str, then: str) -> None:
    model = _build(first, then).model
    a, b = ([(p.value, s.x) for p, s in symbols_of(model, f"G1/{'K1' if n == 'coil' else n}")] for n in (first, then))
    assert (max(a) if first != "coil" else min(a)) < min(b)


@pytest.mark.parametrize("order", [("S1", "coil"), ("S1", "K1")])
def test_an_order_within_one_circuit_is_a_warning(order: tuple[str, str]) -> None:
    expect_codes(_build(*order), "ORDER_NOT_DRAWN")


def _lamp(d: Any, n: int, **where: Any) -> tuple[Any, Any]:
    """Group Pn with lamp Hn on its own supply: the lamp and the group."""
    with d.group(f"P{n}", f"Pump {n}") as group:
        h, g = d.device(f"H{n}", "DEMO-LAMP-24", **where), d.device(f"G{n}", "DEMO-PSU-24", **where)
        fr.series(getattr(g.output, "+"), h.lamp[1], wire=(BU, 0.5))
        fr.series(h.lamp[2], getattr(g.output, "-"), wire=(BU, 0.5))
    return h, group


def _spread(*orders: tuple[str, str]) -> Any:
    """Lamp circuits H1 to H4 in groups P1 to P4, H4 in location EXT, lamp H9 on no wire, P1 and P3 on one sheet, and `orders`."""
    d = _design()
    cab, ext = d.location("CAB", "Cabinet"), d.location("EXT", "Field")
    documents = cabinet_document(cab), cabinet_document(ext)
    named: dict[str, Any] = {}
    for n in range(1, 5):
        named[f"H{n}"], named[f"P{n}"] = _lamp(d, n, location=ext if n == 4 else cab)
    named["H9"] = d.device("H9", "DEMO-LAMP-24")
    fr.layout.sheet(named["P1"], named["P3"])
    for order in orders:
        fr.layout.order(*(named[n] for n in order))
    return built(d, *documents, builder=("order_spread", orders), make=lambda: fr.build(d, *documents))


@pytest.mark.rule("ORDER-DEVICES")
@pytest.mark.parametrize("order", [("H2", "H1"), ("H2", "H3"), ("P2", "P3"), ("H1", "H4"), ("H4", "H1"), ("H9", "H1")])
def test_an_order_the_drawing_does_not_show_is_a_warning(order: tuple[str, str]) -> None:
    expect_codes(_spread(order), "ORDER_NOT_DRAWN")


_CHAIN = (("P1", "P2"), ("P2", "P3"), ("H3", "H1"))


@pytest.mark.parametrize(("orders", "offered"), [((("H2", "H1"),), True), ((("P2", "P3"),), False), (_CHAIN, False)])
def test_only_two_unordered_groups_are_told_to_order_the_groups(orders: tuple[tuple[str, str], ...], offered: bool) -> None:  # noqa: FBT001
    text = "".join(f.message for f in _spread(*orders).findings if f.code == "ORDER_NOT_DRAWN")
    assert "order the group it stands beside, or remove the pair" in text
    assert ("(order the groups)" in text) is offered


class _Io(NamedTuple):
    H: Any


@fr.unit("demo-order-unit", revision=1, interface_version=1, date="2026-12-28", text="First issue", by="XX")
def _unit(u: Any) -> _Io:
    (h, first), (_, second), (_, third) = (_lamp(u, n) for n in (1, 2, 3))
    fr.layout.sheet(first, third)
    fr.layout.order(second, third)
    return _Io(h)


def test_a_shared_group_name_prints_with_its_unit() -> None:
    d = _design()
    d.add(_unit, "U1")
    for n in (2, 3):
        with d.group(f"P{n}", "Valves"):
            d.device(f"H{n + 5}", "DEMO-LAMP-24")
    documents = cabinet_document(d.location("CAB", "Cabinet")), fr.document("demo-order-unit", "demo-order-unit", pages=(fr.PageKind.SCHEMATIC,))
    result = built(d, *documents, builder=("order_shared",), make=lambda: fr.build(d, *documents))
    (text,) = [f.message for f in result.findings if f.code == "ORDER_NOT_DRAWN"]
    assert "the circuits of P2 in demo-order-unit before those of P3 in demo-order-unit" in text
    assert "aspect_node" not in text


def test_an_order_the_sheet_shows_is_no_warning() -> None:
    assert "ORDER_NOT_DRAWN" not in {f.code for f in _spread(("H3", "H2")).findings}


def test_two_calls_in_opposite_order_are_a_cycle() -> None:
    expect_codes(_build("S1", "H1", back=True), "ORDER_HINT_CYCLE")


def test_groups_and_devices_are_never_mixed() -> None:
    with pytest.raises(fr.AuthorError, match="takes group handles"):
        _build("group", "H1")
