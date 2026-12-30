"""Across PDFs the tag is the join: a copy with no where line is joined only when each placement prints its tag (R7079)."""

from types import SimpleNamespace
from typing import TYPE_CHECKING

from fransys_el import drawn_where

from fransys_model.kernel import Id
from fransys_model.layout import Page

if TYPE_CHECKING:
    import pytest

P1, P2 = Id[Page](kind="page", value="p1"), Id[Page](kind="page", value="p2")


def test_a_copy_with_no_where_line_joins_only_when_each_placement_prints_its_tag(monkeypatch: pytest.MonkeyPatch) -> None:
    texts = [[SimpleNamespace(owner="sym", kind="TAG", text="-X1:1")] for _ in (P1, P2)]
    pages = {page: SimpleNamespace(drawing=SimpleNamespace(texts=held)) for page, held in zip((P1, P2), texts, strict=True)}
    net = SimpleNamespace(owners={"s": "sym"}, ids={"s": "s"}, pages=pages)
    monkeypatch.setattr(drawn_where, "port_function", lambda _model, _port: "f")
    monkeypatch.setattr(drawn_where, "symbol_placements", lambda *_: [(P1, None), (P2, None)])
    monkeypatch.setattr(drawn_where, "first_places", lambda *_: ())
    assert drawn_where.where_joined(None, net) == {"s"}  # ty: ignore[invalid-argument-type] - doubles
    texts[1].clear()
    assert drawn_where.where_joined(None, net) == set()  # ty: ignore[invalid-argument-type] - doubles
