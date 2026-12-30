"""R7425: an arrow names every conductor of its fan that runs over its cut, and only conductors, at each step that moves its ends."""

from itertools import pairwise
from types import SimpleNamespace
from typing import Any, cast

import pytest

from fransys_layout.core import PinRef
from fransys_layout.core.cut_ends import rows_of
from fransys_layout.core.cut_loss import arrowed
from fransys_layout.core.cut_refs import references
from fransys_layout.core.values import Ref, RefEnd, RefKind

P = {n: PinRef(n, "p") for n in ("F1", "F2", "S1", "K24", "KA1", "X8")}
WIRES = tuple(pairwise(P.values()))


def _planned(*rows: str, links: Any = (), paged: bool = False) -> list[Ref]:
    """The references of a page of `rows`; a name off the net stands for a column of another net."""
    seq = [n for r in rows for n in r.split()]
    state, start = None, 0
    for r in rows:
        state, start = SimpleNamespace(prev=state, start=start), start + len(r.split())
    plan: Any = [(0, len(seq) - 1, state)]
    lane = tuple((seq.index(n), p) for n, p in P.items())
    cut: Any = SimpleNamespace(
        bounds=[SimpleNamespace(fans=("f:x",), nets=("f:x",) if links else ()) for _ in seq], seq=[SimpleNamespace(column=n) for n in seq]
    )
    if paged:
        one = len(rows[0].split())
        plan = cast("Any", [(0, one - 1, SimpleNamespace(prev=None, start=0)), (one, len(seq) - 1, SimpleNamespace(prev=None, start=one))])
    maps = ({q: k for k, (a, z, _) in enumerate(plan) for q in range(a, z + 1)}, rows_of(plan))
    return references(
        cut,
        plan,
        maps,
        {"f:x": (lane,)},
        {RefKind.ARROW: [w for w in WIRES if frozenset(w) not in links], RefKind.TAG: [w for w in WIRES if frozenset(w) in links]},
    )


def _names(ref: Ref) -> list[set[PinRef]]:
    return [{p for p in (e.pin, *e.also) if p} for e in ref.ends]


@pytest.mark.parametrize("rows", [("F2 S1 K24 X8", "Q1", "F1", "KA1"), ("F1 F2 S1", "X8", "Q1", "K24 KA1")])
def test_two_arrows_that_meet_in_a_row_with_no_pin_become_one_conductor(rows: tuple[str, ...]) -> None:
    pairs = [tuple(e.pin for e in r.ends) for r in _planned(*rows)]
    assert [p for p in pairs if p not in WIRES and p[::-1] not in WIRES] == []


def test_an_arrow_names_every_conductor_over_its_cut() -> None:
    (ref,) = _planned("F1 K24", "F2 S1 KA1 X8")
    assert _names(ref) == [{P["F1"], P["K24"]}, {P["F2"], P["S1"], P["KA1"]}]


def test_a_cross_links_conductor_has_a_tag_pair_over_a_page_cut_and_its_wire_over_a_row_cut() -> None:
    """R7523: a conductor has one home, so no arrow of the trunk names it too."""
    link, rows = [frozenset(WIRES[0])], ("F1", "F2 S1 K24 KA1 X8")
    assert _planned(*rows, links=link) == []
    assert [(r.kind, _names(r)) for r in _planned(*rows, links=link, paged=True)] == [(RefKind.TAG, [{P["F1"]}, {P["F2"]}])]


def test_an_arrow_whose_pins_a_loss_withholds_moves_to_no_pin_its_conductor_does_not_reach() -> None:
    """Neither end moves to the pin beside it: F1 and X8 stand on the same trunks, and no conductor joins them."""
    wires = set(WIRES)
    ends = (RefEnd(1, "c", P["K24"], 0, also=(P["F1"],)), RefEnd(2, "c", P["KA1"], 0, also=(P["F2"],)))
    (left,) = arrowed([Ref("f:x", RefKind.ARROW, ends, 0)], wires, {P["K24"], P["KA1"]})
    assert _names(left) == [{P["F1"]}, {P["F2"]}]
    assert arrowed([left], wires, {P["F1"]}) == []
