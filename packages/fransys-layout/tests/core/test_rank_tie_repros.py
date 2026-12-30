"""RANK-INVARIANCE repros at the core seam, no salt (FABLE-SYMBOL-TIE section 8; spec s4 P0).

The cut breaks a tie by the text of an id. The repro has a baseline half that
passes today, so its strict xfail (tests/gap_flip_other.toml, R272) fails only on the tie: P2
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_layout.core import Facts, Hints, PlacementProblem, Size

from .cut_fixtures import net, side
from .pipeline_fixtures import cut_of
from .test_respell import OPTIONS

if TYPE_CHECKING:
    from collections.abc import Mapping

SWAP = {"A 1": "A 2", "A 2": "A 1", "B 1": "B 1", "B 2": "B 2"}
IDS = tuple(SWAP)


def _cut_problem(spelling: Mapping[str, str]) -> PlacementProblem:
    """Four equal symbols in one group, two items, one net over A 1, B 1, B 2; a page fits two."""
    items = {"A 1": "I1", "A 2": "I1", "B 1": "I2", "B 2": "I2"}
    syms = tuple(replace(side(spelling[i], 40, 40, "G"), item=items[i]) for i in IDS)
    pins = (f"{spelling['A 1']}.e", f"{spelling['B 1']}.e", f"{spelling['B 2']}.e")
    return PlacementProblem(Size(150, 200), syms, (net("n", *pins),), Facts(far_ends=()), Hints())


def _pages(spelling: Mapping[str, str]) -> set[frozenset[str]]:
    """The symbols of each page, named by the first spelling (the cut's columns are `c:<sym>`)."""
    back = {new: old for old, new in spelling.items()}
    result = cut_of(_cut_problem(spelling), OPTIONS)
    return {frozenset(back[c.removeprefix("c:").split("#")[0]] for r in p.rows for c in r.columns) for p in result.spec.pages}


def test_the_four_symbols_page_in_two_pages_of_two_whatever_they_are_named() -> None:
    """Baseline: exactly one split fits, so two pages of two columns, in either spelling."""
    for spelling in ({i: i for i in IDS}, SWAP):
        pages = _pages(spelling)
        assert sorted(len(p) for p in pages) == [2, 2], spelling


def test_swapping_two_symbol_ids_leaves_the_cut_as_it_was() -> None:
    """`_search` starts from symbol rank, not id text: A 1 and A 2 swapped leave the split (R6163)."""
    assert _pages({i: i for i in IDS}) == _pages(SWAP)
