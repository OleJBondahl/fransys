"""TEXT-FORMS and ONE-DATA-MANY-VIEWS: whole-class tests over every drawn text of the demo skid and every item two drawing sets hold."""

from collections import defaultdict

import pytest
from _factory import built
from test_build_drawings import _skid_drafts
from test_same_page_black_box_gets_a_drawn_wire import _build
lazy import fransys as fr

from fransys_model.derive import is_black_box_item, set_context
from fransys_model.derive.black_box import drawing_set_is_replica_only
from fransys_model.layout import DrawingSet, Page, layout_of
from fransys_model.layout.page_slices import page_members
from fransys_model.vocab.tables import functions, items
lazy from fransys_model.kernel import Id
lazy from fransys_model.vocab import Item


@pytest.fixture(scope="module")
def skid() -> fr.BuildResult:
    return built(*_skid_drafts())


@pytest.fixture(scope="module")
def black_box(tmp_path_factory: pytest.TempPathFactory) -> fr.BuildResult:
    return _build(tmp_path_factory.mktemp("black-box"))


@pytest.mark.rule("TEXT-FORMS")
def test_every_tag_marking_where_and_title_text_of_the_skid_is_its_derive_functions_value(skid: fr.BuildResult) -> None:
    tags = [t for d in skid.drawings.values() for t in d.texts if getattr(t, "kind", "") == "TAG" and t.owner]
    assert len(tags) > 50
    assert [f.message for f in skid.findings if f.code == "PRINTED_TEXT_WRONG"] == []


def _sets_of_items(result: fr.BuildResult) -> dict[Id[Item], set[Id[DrawingSet]]]:
    model = result.model
    table = functions(model)
    held: dict[Id[Item], set[Id[DrawingSet]]] = defaultdict(set)
    for page in layout_of(model, Page).values():
        for row in page_members(model, page):
            if row.function is not None:
                held[table[row.function].item].add(page.drawing_set)
    return held


@pytest.mark.rule("ONE-DATA-MANY-VIEWS")
def test_an_item_two_drawing_sets_hold_is_real_in_its_own_unit_and_a_black_box_elsewhere(black_box: fr.BuildResult) -> None:
    model = black_box.model
    sets = layout_of(model, DrawingSet)
    shared = {item: held for item, held in _sets_of_items(black_box).items() if len(held) > 1}
    assert shared
    for item, held in shared.items():
        views = {s: is_black_box_item(model, item, set_context(sets[s])) for s in held}
        assert sorted(views.values()) == [False, True], "one real drawing and one black box, never two of one kind"
        real = next(s for s, boxed in views.items() if not boxed)
        assert set_context(sets[real]) == items(model)[item].unit


@pytest.mark.rule("ONE-DATA-MANY-VIEWS")
def test_a_drawing_set_holding_a_real_item_and_a_black_box_item_is_not_replica_only(black_box: fr.BuildResult) -> None:
    """Catches `all` read as `any`: one black-box item must not make a set with real content replica-only."""
    model = black_box.model
    sets = layout_of(model, DrawingSet)
    held = _sets_of_items(black_box).items()
    mixed = [s for s in sets if {is_black_box_item(model, i, set_context(sets[s])) for i, h in held if s in h} == {False, True}]
    assert mixed
    assert not any(drawing_set_is_replica_only(model, s) for s in mixed)
