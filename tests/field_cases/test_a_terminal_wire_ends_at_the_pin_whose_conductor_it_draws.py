"""Field case: a terminal with a conductor on each pin ran its wire through its own reference; `net_ends` took the pin by name (R5571)."""

from itertools import pairwise
lazy from pathlib import Path

import fransys as fr
import test_a_contained_units_page_routes_when_the_container_lands_cores_on_its_interface as unit
from _drawn_pages import drawn_pages, markers_in, note
from _model_build_cover import CABINET_PAGES, subject_name

lazy from fransys_layout.drawing import DrawnSymbol


def _enters(a: tuple[int, int], b: tuple[int, int], marker: DrawnSymbol) -> bool:
    box = marker.outline
    (x0, y0), (x1, y1) = a, b
    return box is not None and max(x0, x1) > box.x and min(x0, x1) < box.x + box.w and max(y0, y1) > box.y and min(y0, y1) < box.y + box.h


def test_no_wire_enters_the_box_of_a_reference_of_its_own_net(tmp_path: Path) -> None:
    d, room = unit._container()
    (tmp_path / "c.md").write_text("# c\n", encoding="utf-8")
    result = fr.build(d, *[fr.document(subject_name(n), n, pages=CABINET_PAGES, cover=tmp_path / "c.md") for n in (unit._u1.name, room)])
    note(result)
    pages = drawn_pages(result.model).values()
    entering = [
        (m.id, w.id) for g in pages for m in markers_in(g) for w in g.wires if w.net == m.net and any(_enters(a, b, m) for a, b in pairwise(w.points))
    ]
    assert entering == []
