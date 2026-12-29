"""One reference end in two drawing sets is two link markers, never one id twice (LABEL-LADDER).

A net whose ends stand on page 1 of two sets gave the same `layout.link_marker` key from both
sets' write, with a different page: `MergeConflictError` out of build. The set's number is in the key.
"""

import pytest
from conventions_fixtures import drawn_options, house
from fransys_el import build_fitted, symbol_kit
from fransys_el.write_markers import link_markers
from fransys_el.write_pages import SetPlace, Written, drawing_set
from kit_instances import INSTANCES

from electrical_symbols import LIBRARY
from fransys_layout.core import solve
from fransys_model.kernel import make_id
from fransys_model.layout import DrawingSet, Page, PageRole


def _page(number: int, n: int) -> Page:
    key = ("test", str(number), str(n))
    return Page(
        id=make_id(Page, key), key=key, drawing_set=make_id(DrawingSet, key[:2]),
        number=n, role=PageRole.POWER,
        sheet_format=None, groups=(), produced_by="t",
    )  # fmt: skip


@pytest.fixture(scope="module", params=["w07"])
def sets(request):
    """The markers of one layout written as set 1 and as set 2, whose pages have other ids.

    w06 draws no marker pair now; w07 does (its build draws every connection, R1532).
    """
    model = INSTANCES[request.param]()
    kit = symbol_kit(model, LIBRARY)
    conventions = house()
    kit, (problem, _), _ = build_fitted(model, kit, conventions, LIBRARY)
    layout = solve(problem, drawn_options(model, kit, problem, conventions))
    nos = {m.page for m in layout.annotations.markers}
    found = []
    for number in (1, 2):
        pages = {n: _page(number, n) for n in nos}
        owner = drawing_set(SetPlace(number=number))
        found.append(link_markers(Written(model, layout, problem, kit, LIBRARY, pages, owner, None)))
    return model, found


def test_a_marker_of_two_sets_has_two_keys(sets) -> None:
    _, (first, second) = sets
    assert len(first) == len(second)
    assert not {m.key for m in first} & {m.key for m in second}
    assert not {m.id for m in first} & {m.id for m in second}
