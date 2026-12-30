"""Field case: two units wired by cables, both ends printed in one PDF, so each cut stub prints the page and cell of its far pin.
The bug (KI-1088): neither line of that stub was a link there."""

import re
lazy from pathlib import Path

import fransys as fr
from _model_build_cover import CABINET_PAGES
from fransys._link_boxes import link_boxes
from fransys._settings_library import library_of
from test_page_nav import _compare
from test_wires_of_one_potential_between_two_units_stay_apart import _system

from fransys_model.derive import documents, drawn_pages
from fransys_model.derive.drawing_text import marker_text
from fransys_model.derive.page_nav import reference_links
from fransys_model.layout import LinkMarker, Page, StarKind, layout_of

_PLACE = re.compile(r"p\d+:\w+$")


def test_each_line_of_a_cut_stub_links_to_the_cell_it_prints_or_stands_over(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    d.add(_system, "U1")
    cover = tmp_path / "cover.md"
    cover.write_text("# Two sides\n", encoding="utf-8")
    result = fr.build(d, fr.document("demo-two-sides", "demo-two-sides", pages=CABINET_PAGES, cover=cover))
    model = result.model
    boxes = link_boxes(model, result.drawings, library_of(result.settings))
    markers, pages = layout_of(model, LinkMarker), layout_of(model, Page)
    seen = [link for link, _ in _compare(result, tmp_path / "out")]  # every annotation of the compiled PDF, checked
    cited = 0
    for document in documents(model):
        printed = {page.id for page in drawn_pages(model, document)}
        for stub in (m for m in markers.values() if m.page in printed and m.star is StarKind.OFF):
            cells = [found.group() if (found := _PLACE.search(line)) else None for line in marker_text(model, document, stub).split("\n")]
            if not any(cells):
                continue
            x, y, width, height = boxes[stub.id]
            links = reference_links(model, document, pages[stub.page].id, boxes)
            own = [k for k in links if (k.x, k.width) == (x, width) and y <= k.y < y + height]
            assert [k.target for k in own] == [cell or cells[at + 1] for at, cell in enumerate(cells)]
            assert all(k in seen for k in own)
            cited += 1
    assert cited
