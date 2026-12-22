"""Stability on the example-sized fixture of `dd_stability_fixture`.

A change in one group moves records only on the pages that hold it and
on the pages in-order packing refills after it; pages before are byte-identical; a page that
"""

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest
from _drawn_pages import drawn_pages, markers_in

from fransys_model.kernel import Model
from fransys_model.layout import Page, layout_of

_PATH = Path(__file__).resolve().parents[4] / "tests" / "dd_stability_fixture.py"
# Root tests run under `--import-mode=importlib`: load the sibling helper by path, once.
_FIXTURE = sys.modules.get("dd_stability_fixture")
if _FIXTURE is None:
    _SPEC = importlib.util.spec_from_file_location("dd_stability_fixture", _PATH)
    assert _SPEC is not None
    assert _SPEC.loader is not None
    _FIXTURE = importlib.util.module_from_spec(_SPEC)
    sys.modules["dd_stability_fixture"] = _FIXTURE
    _SPEC.loader.exec_module(_FIXTURE)

_DRAWN: dict[Any, Any] = {}  # model digest -> page Drawings, read at build time (the facade's memo is short)


def build_result(**options):
    """The fixture's build with its page Drawings kept here."""
    assert _FIXTURE is not None
    for _ in range(2):
        result = _FIXTURE.build_result(**options)
        if result.model.digest in _DRAWN:
            return result
        try:
            _DRAWN[result.model.digest] = dict(drawn_pages(result.model))
        except LookupError:  # the fixture's own cache outlived the memo: build again
            _FIXTURE.build_result.cache_clear()
        else:
            return result
    return result


def build(**options) -> Model:
    model = build_result(**options).model
    assert isinstance(model, Model)
    return model


def _drawn_of(model: Model) -> dict[Any, Any]:
    return _DRAWN[model.digest]


group_names = _FIXTURE.group_names

_ALL = ("symbols", "wires", "markers", "texts", "outlines")
_GEOMETRY = ("symbols", "wires", "texts", "outlines")  # the old placements, routes and labels


def _dump(drawn: dict[Any, Any], page_id, parts: tuple[Any, ...] = _ALL) -> tuple[Any, ...]:
    """What one page's Drawing holds of `parts`, in the order the core drew it."""
    drawing = drawn.get(page_id)
    return () if drawing is None else tuple(repr(getattr(drawing, part)) for part in parts)


def _by_group_set(model: Model) -> dict[Any, Any]:
    """The page ids by the set of group names each page holds."""
    names = group_names(model)
    return {frozenset(names[g.group] for g in page.groups): page.id for page in layout_of(model, Page).values()}


def _first_page(before: Model, after: Model, group: str) -> int:
    """The lowest page number that holds `group` in either model."""
    return min(
        page.number for m in (before, after) for page in layout_of(m, Page).values() if group in {group_names(m)[g.group] for g in page.groups}
    )


def _moved_before_the_group(before: Model, after: Model, group: str, kinds: tuple[Any, ...]) -> list[Any]:
    """The pages numbered before `group`'s first page whose records differ."""
    first = _first_page(before, after, group)
    early = [p.id for p in layout_of(before, Page).values() if p.number < first]
    one, other = dict(_drawn_of(before)), dict(_drawn_of(after))
    return [page for page in early if _dump(one, page, kinds) != _dump(other, page, kinds)]


def _moved_on_kept_pages(before: Model, after: Model, kinds: tuple[Any, ...], changed: str, drawn_after=None) -> list[Any]:
    """Pages that keep their set of groups and hold no `changed` group whose
    records differ. A page holding the changed group changes by definition: it is exempt."""
    one, other = _by_group_set(before), _by_group_set(after)
    d_one, d_other = dict(_drawn_of(before)), dict(drawn_after or _drawn_of(after))
    return sorted(
        (sorted(kept), one[kept].value[:8])
        for kept in one.keys() & other.keys()
        if changed not in kept and _dump(d_one, one[kept], kinds) != _dump(d_other, other[kept], kinds)
    )


@pytest.mark.parametrize("extra", ["E"])
def test_the_pages_before_the_changed_groups_first_page_are_byte_identical(extra: str) -> None:
    """Placements, routes and labels on the earlier pages do not move."""
    # UNDO: stages/partition.py partition: right-aligned packing,
    # `for page in [p[::-1] for p in pack(runs[::-1], ...)][::-1]` (probed, fails for [C]).
    before, after = build(), build(extra=extra)
    first = _first_page(before, after, extra)
    assert first >= 2
    assert _moved_before_the_group(before, after, extra, _GEOMETRY) == []
    drawn = dict(_drawn_of(before))
    assert all(_dump(drawn, p.id, _GEOMETRY) for p in layout_of(before, Page).values() if p.number < first)


@pytest.mark.parametrize("extra", ["E"])
def test_a_page_that_keeps_its_groups_is_byte_identical_apart_from_its_number(extra: str) -> None:
    """A page with the same group set, holding no changed group, is identical."""
    # UNDO: stages/place.py place: a page-local offset by the total placement count (which the
    # extra relay changes) leaks the change onto pages that do not hold it.
    before, after = build(), build(extra=extra)
    kept = _by_group_set(before).keys() & _by_group_set(after).keys()
    assert {group for pages in kept if extra not in pages for group in pages}
    assert _moved_on_kept_pages(before, after, _GEOMETRY, extra) == []


def _marker_keys_on_kept_pages(before: Model, after: Model, changed: str) -> list[Any]:
    """On pages that keep their group set and hold no `changed` group, the pages
    whose marker ids (the render ids of the marker records, which their keys make) changed."""
    one, other = _by_group_set(before), _by_group_set(after)
    drawn = [dict(_drawn_of(m)) for m in (before, after)]

    def keys(model_drawn, page) -> set[Any]:
        return {m.id for m in markers_in(model_drawn[page])}

    return sorted(
        sorted(kept) for kept in one.keys() & other.keys() if changed not in kept and keys(drawn[0], one[kept]) != keys(drawn[1], other[kept])
    )


# A derived key that holds a page or position (`star/1/4` -> `star/1/5`) does not show with
# one extra relay on this fixture: since each group has a page of its own, so no page number
# moves when a relay joins a group. The reproduction that shifts a later page is
# `test_a_marker_key_survives_an_extra_relay_that_shifts_a_later_page` below.
@pytest.mark.parametrize("extra", ["B", "E"])
def test_a_derived_key_never_changes_because_of_another_group(extra: str) -> None:
    """Per model-0025, the link-marker keys of a page that keeps its groups stay."""
    # UNDO: engines/schematic/write/markers.py link_markers.key_to: append `str(len(layout.placed))`
    # to the returned tuple (probed, fails for [B]..[F]). Appending `str(one.page)` fails none of
    # them, since no page shifts here: that is the job of
    # `test_a_marker_key_survives_an_extra_relay_that_shifts_a_later_page`.
    before, after = build(), build(extra=extra)
    kept = _by_group_set(before).keys() & _by_group_set(after).keys()
    assert {group for pages in kept if extra not in pages for group in pages}
    assert _marker_keys_on_kept_pages(before, after, extra) == []
