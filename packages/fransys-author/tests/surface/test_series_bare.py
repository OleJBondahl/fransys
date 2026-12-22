"""A series between two functions with no line side pairs their pins in pin order (C6.2)."""

from typing import Any

import fransys as fr
import pytest
from author_catalogue import _ORIGIN, _function, _library, _part
from fransys_author import AuthorError
from fransys_author.surface import design
from series_parts import series_library

from fransys_model.kernel import Draft, make_id
from fransys_model.vocab import Conductor, FunctionKind, PartCategory, TerminalBoundary, TerminalTemplate

WIRE = ("BK", 0.75)
# (mpn, [(name, marking)] in the part file's order)
_CONNECTORS = {
    "TEST-CONN-4": [("1", "1"), ("2", "2"), ("3", "3"), ("4", "4")],
    "TEST-CONN-3": [("1", "1"), ("2", "2"), ("3", "3")],
    "TEST-CONN-NAMED": [("a", "1"), ("b", "2")],
    "TEST-CONN-NAMED-REVERSED": [("b", "1"), ("a", "2")],
    "TEST-CONN-OTHER": [("x", "1"), ("y", "2")],
}


@pytest.fixture(scope="module")
def lib() -> Draft:
    draft = series_library()
    library = _library(draft, "test-bare")
    for mpn, pins in _CONNECTORS.items():
        part = _part(
            draft, library, manufacturer="TestCo", mpn=mpn,
            category=PartCategory.CONNECTOR, letter="J",
        )  # fmt: skip
        fn = _function(draft, part, "x", FunctionKind.CONNECTOR)
        for name, marking in pins:
            key = (*fn.key, "port", name)
            draft.add(
                TerminalTemplate(
                    id=make_id(TerminalTemplate, key),
                    key=key,
                    function=fn.id,
                    name=name,
                    boundary=TerminalBoundary.GENERIC,
                    marking=marking,
                ),
                origin=_ORIGIN,
            )
    return draft


def _wires(d) -> set[frozenset[Any]]:
    return {frozenset((r.a, r.b)) for r in d.draft().records() if isinstance(r, Conductor)}


def _pairs(a, b, names: list[tuple[str, str]]) -> set[frozenset[Any]]:
    return {frozenset((getattr(a, x).id, getattr(b, y).id)) for x, y in names}


def test_two_four_pin_connectors_pair_one_to_one_in_pin_order(lib: Draft) -> None:
    d = design(lib, location="C1")
    j1, j2 = d.device("X2", "TEST-CONN-4"), d.device("X3", "TEST-CONN-4")
    fr.series(j1.x, j2.x, wire=WIRE)
    assert _wires(d) == _pairs(j1.x, j2.x, [(n, n) for n in "1234"])


def test_two_four_pin_connectors_pair_one_to_one_in_pin_order_through_a_four_core_cable(lib: Draft) -> None:
    d = design(lib, location="C1")
    j1, j2 = d.device("X4", "TEST-CONN-4"), d.device("X5", "TEST-CONN-4")
    fr.series(j1.x, d.cable("W5", "TEST-CBL-4N"), j2.x, wire=WIRE)
    assert _wires(d) == _pairs(j1.x, j2.x, [(n, n) for n in "1234"])


def test_pins_with_other_names_pair_in_pin_order_through_a_cable(lib: Draft) -> None:
    d = design(lib, location="C1")
    j1, j2 = d.device("X2", "TEST-CONN-NAMED"), d.device("X3", "TEST-CONN-OTHER")
    w1 = d.cable("W1", "TEST-CBL-3")
    fr.series(j1.x, w1, j2.x, wire=WIRE)
    cores = {frozenset((r.a, r.b)) for r in d.draft().records() if isinstance(r, Conductor)}
    assert cores == _pairs(j1.x, j2.x, [("a", "x"), ("b", "y")])


def test_a_strip_between_carries_the_pairs(lib: Draft) -> None:
    d = design(lib, location="C1")
    j1, j2 = d.device("X2", "TEST-CONN-3"), d.device("X3", "TEST-CONN-3")
    x1 = d.terminal_strip("X1", "TEST-TERM", 3)
    fr.series(j1.x, x1, j2.x, wire=WIRE)
    assert len(_wires(d)) == 6


def test_unequal_pin_counts_name_both(lib: Draft) -> None:
    d = design(lib, location="C1")
    j1, j2 = d.device("X2", "TEST-CONN-4"), d.device("X3", "TEST-CONN-3")
    with pytest.raises(AuthorError, match=r"X2\.x has 4 pins and X3\.x has 3"):
        fr.series(j1.x, j2.x, wire=WIRE)


def test_equal_pin_names_in_different_orders_name_both_orders(lib: Draft) -> None:
    d = design(lib, location="C1")
    j1, j2 = d.device("X2", "TEST-CONN-NAMED"), d.device("X3", "TEST-CONN-NAMED-REVERSED")
    with pytest.raises(AuthorError, match=r"a, b against b, a"):
        fr.series(j1.x, j2.x, wire=WIRE)


def test_a_sideless_function_in_the_middle_raises(lib: Draft) -> None:
    d = design(lib, location="C1")
    j1, j2, j3 = (d.device(f"X{i}", "TEST-CONN-3") for i in (1, 2, 3))
    with pytest.raises(AuthorError, match=r"X2\.x has no line/load pole pair.*x2\.x\.terminals"):
        fr.series(j1.x, j2.x, j3.x, wire=WIRE)


def test_a_sideless_end_against_a_supply_raises(lib: Draft) -> None:
    d = design(lib, location="C1")
    psu = d.device("G1", "TEST-PSU-24V")
    dc = d.dc_supply("24VDC", psu.out)
    j1 = d.device("X2", "TEST-CONN-NAMED")
    with pytest.raises(AuthorError, match=r"X2\.x has no line/load pole pair.*x2\.x\.terminals"):
        fr.series(dc.plus, j1.x, wire=WIRE)
