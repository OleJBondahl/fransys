"""LC1 (layout-0215): a tall column cut between its rows, through the public API.

The engineering shape is the field case's single series of 18 fuses between two terminals, built
by the builder of `tests/field_cases/test_a_long_chain_in_one_block_keeps_its_order.py`
"""

import re
from collections import defaultdict
from typing import Any

import pytest
import test_a_long_chain_in_one_block_keeps_its_order as case
from fransys_el.drawn_identity import net_text
lazy import fransys as fr

_N = 18
_FUSE = re.compile(r"^G\d+$")


@pytest.fixture(scope="module")
def series() -> fr.BuildResult:
    return case._series_result(_N)


@pytest.fixture(scope="module")
def placed(series) -> list[tuple[int, int, int, str]]:
    """Each fuse placement as (page number, x, y, tag), read off the drawn pages."""
    return _drawn_fuses(series)


def _port_tags(model) -> dict[str, str]:
    """Each port's value to its item's tag: a drawn symbol names its ports by value."""
    tables: Any = model.tables
    tags: dict[str, str] = {}
    for pid, port in tables["port"].items():
        tag = tables["item"][tables["function"][port.function].item].tag
        tags[pid.value] = str(getattr(tag, "text", ""))
    return tags


def _drawn_fuses(result) -> list[tuple[int, int, int, str]]:
    """Each fuse symbol the core drew as (page number, x, y, tag); markers are not fuses."""
    tables: Any = result.model.tables
    number = {pid: p.number for pid, p in tables["layout.page"].items()}
    tags = _port_tags(result.model)
    return [(number[pid], s.x, s.y, tags[s.ports[0]]) for pid, drawing in result.drawings.items() for s in drawing.symbols if s.key == "fuse"]


def _marks_and_routes(result) -> tuple[dict[str, list[Any]], set[str]]:
    """The drawn markers by the port value they stand at, and the nets the wires draw."""
    drawings = list(result.drawings.values())
    markers: dict[str, list[Any]] = defaultdict(list)
    for d in drawings:
        for s in d.symbols:
            if s.key.startswith(("reference-arrow", "reference-box")):
                markers[s.ports[0]].append(s)
    return markers, {w.net for d in drawings for w in d.wires}


def test_the_fuses_stand_in_reading_order_and_across_two_x(placed) -> None:
    order = [tag for _, _, _, tag in sorted(placed, key=lambda r: (r[0], r[1], r[2]))]
    assert order == [f"G{i}" for i in range(1, _N + 1)]
    xs_on_a_page = defaultdict(set)
    for page, x, _, _ in placed:
        xs_on_a_page[page].add(x)
    assert max(len(xs) for xs in xs_on_a_page.values()) >= 2


def test_a_wire_across_the_cut_is_a_marker_pair_and_the_rest_are_routes(series) -> None:
    tables: Any = series.model.tables
    tags = _port_tags(series.model)
    x_of = {tag: x for _, x, _, tag in _drawn_fuses(series)}
    markers, routed = _marks_and_routes(series)

    across, between = 0, 0
    for c in tables["conductor"].values():
        fa, fb = tables["port"][c.a].function, tables["port"][c.b].function
        ends = [c.a.value, c.b.value]
        if not all(_FUSE.match(tags[v] or "") for v in ends) or fa == fb:
            continue
        net = net_text(series.model, c.a)
        if x_of[tags[ends[0]]] != x_of[tags[ends[1]]]:
            across += 1
            assert net not in routed
            assert all(len(markers[v]) == 1 for v in ends)
        else:
            between += 1
            assert net in routed
            assert not markers[ends[0]]
            assert not markers[ends[1]]
    assert across >= 1
    assert between >= 1
