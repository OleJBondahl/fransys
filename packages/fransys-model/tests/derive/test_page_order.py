"""One page order and one installed test (render-0015, model-0270)."""

from typing import TYPE_CHECKING

from derive_helpers import numbered_drawing_set
from derive_helpers import numbered_page as _page
from plant import Plant

from fransys_model.derive import (
    document_pages,
    ordered_pages,
)

if TYPE_CHECKING:
    from fransys_model.layout import DrawingSet

_PLANT = Plant()
_UNIT = _PLANT.unit("u", name="u")


def _set(number: int) -> DrawingSet:
    return numbered_drawing_set(_UNIT, number)


def _model(*records):
    plant = Plant()
    plant.add(*_PLANT.records, *records)
    return plant.model()


def test_pages_come_in_set_then_page_order() -> None:
    s1, s2 = _set(1), _set(2)
    pages = (_page(s2, 1), _page(s1, 5), _page(s2, 3), _page(s1, 2))
    model = _model(s1, s2, *pages)
    found = ordered_pages(model)
    assert [p.id for p in found] == [pages[3].id, pages[1].id, pages[0].id, pages[2].id]


def test_pages_can_leave_out_a_replica_only_set(monkeypatch) -> None:
    s1, s2 = _set(1), _set(2)
    pages = (_page(s1, 1), _page(s2, 1))
    model = _model(s1, s2, *pages)
    monkeypatch.setattr(document_pages, "is_replica_only_undrawn", lambda _m, s: s.number == 2)
    assert [p.id for p in ordered_pages(model, include_replica_only=False)] == [pages[0].id]
    assert [p.id for p in ordered_pages(model)] == [pages[0].id, pages[1].id]
