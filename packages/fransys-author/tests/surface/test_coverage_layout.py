"""`d.layout.*` and the function handle: each hint writes the engine's records."""

from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import fransys as fr
import pytest
from fransys_author import AuthorError
from fransys_author.surface import design

lazy from fransys_model.kernel import Draft

_NAMES = ("a", "b", "k1", "k2")


def _two(parts: Draft):
    d = design(parts)
    with d.group("A", "First") as a:
        k1 = d.device("K1", "TEST-RLY-2CO")
    with d.group("B", "Second") as b:
        k2 = d.device("K2", "TEST-RLY-2CO")
    return d, a, b, k1, k2


def _engine(parts: Draft):
    e = design(parts)._engine
    a, b = e.group("A", "First"), e.group("B", "Second")
    k1 = e.item("TEST-RLY-2CO", name="A/K1", designation="K1", group=a)
    k2 = e.item("TEST-RLY-2CO", name="B/K2", designation="K2", group=b)
    return e, a, b, k1, k2


def _hint_pair(parts: Draft, surface_call, engine_call) -> list[Any]:
    d, *s = _two(parts)
    surface_call(d.layout, SimpleNamespace(**dict(zip(_NAMES, s, strict=True))))
    e, *g = _engine(parts)
    engine_call(e, SimpleNamespace(**dict(zip(_NAMES, g, strict=True))))
    got = {(type(r).__name__, r.key): r for r in d.draft().records()}
    assert got == {(type(r).__name__, r.key): r for r in e.draft().records()}
    return list(got.values())


def test_function_yields_its_handle_and_it_works_after_the_block(parts: Draft) -> None:
    _, a, b, *_ = _two(parts)
    fr.layout.order(a, b)
    assert a.key != b.key


def test_order(parts: Draft) -> None:
    _hint_pair(parts, lambda _lay, h: fr.layout.order(h.a, h.b), lambda e, h: e.order(h.a, h.b))


@pytest.mark.parametrize("keyword", ["text_height_mm", "min_text_height_mm"])
def test_the_surface_profile_refuses_the_removed_text_height_keywords(parts: Draft, keyword: str) -> None:
    """R850: the text heights left the profile; a consumer passing one gets a TypeError naming it."""
    kwargs: dict[str, Any] = {keyword: Decimal("1.8")}
    with pytest.raises(TypeError, match=keyword):
        design(parts).layout.profile(**kwargs)


def test_a_prefixed_function_name_never_reaches_a_hint(parts: Draft) -> None:
    d = design(parts)
    with pytest.raises(AuthorError), d.group("=A", "First"):
        pass
    assert {type(r).__name__ for r in d.draft().records()} == {"WiringTable"}  # only the design's own table (R5676)


def test_the_layout_doors_hold_exactly_order_sheet_connector_view_and_profile_two_keywords() -> None:
    """API-022 A1: an exact allow-list, so a deleted hint added back (chain, side, ...) fails here."""
    import inspect

    from fransys_author.surface import Layout

    names = {n for n, v in vars(Layout).items() if not n.startswith("_") and callable(v)}
    assert names == {"profile"}
    assert {n for n, v in vars(type(fr.layout)).items() if not n.startswith("_") and callable(v)} == {"order", "sheet", "connector_view"}
    assert set(inspect.signature(Layout.profile).parameters) == {"self", "hide_unused_pins", "connector_view"}
