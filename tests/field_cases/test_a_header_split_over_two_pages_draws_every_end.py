"""A keypad's two headers stand on two pages of the panel that wires them: each stand prints where its own pins stand (NESTED-PIN-CELL)."""

from collections import Counter

import fransys as fr
import test_a_tag_at_a_pin_wired_on_to_a_keypad_header_names_the_far_pin as case
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document

from electrical_symbols import LIBRARY
from fransys_layout.symbols import frame_cell
from fransys_model.derive import position_at
from fransys_model.derive.page_nav import page_anchors
from fransys_model.layout import FrameCell, Page, layout_of, sheet_format_of
from fransys_model.vocab.tables import documents


@fr.unit("panel", revision=1, interface_version=1, date="2026-12-22", text="Panel", by="XX")
def _panel(u: fr.Design):
    return case._panel(u, ())


def test_a_header_split_over_two_pages_draws_every_end() -> None:
    d = fr.design("demo_parts")
    d.add(_panel, "U2")
    built = fr.build(d, unit_document("panel"))
    assert Counter(f.code for f in built.findings)["CONNECTION_NOT_DRAWN"] == 0
    places = [t for page in drawn_pages(built.model).values() for t in page.texts if t.kind == "WHERE"]
    assert sorted(t.text for t in places) == ["p2:2A", "p2:3B", "p3:3B", "p3:6B"]
    pages, seen = layout_of(built.model, Page), [(p, t) for p, d in built.drawings.items() for t in d.texts]
    for page, t in (one for one in seen if one[1].kind == "WHERE"):
        (tag,) = [x for p, x in seen if p == page and x.kind == "TAG" and x.owner == t.owner]
        ((far, x),) = [(p, x) for p, x in seen if p != page and x.kind == "TAG" and x.text.endswith(tag.text.removeprefix("-A2"))]
        boxes = [b for b in built.drawings[far].symbols if b.key == "generic-box" and [v for _, v in b.slots] == list("1234")]
        pins = min(boxes, key=lambda b: abs(b.x - x.box.x) + abs(b.y - x.box.y))  # the far header's pin box, by its tag
        cell = frame_cell(LIBRARY, sheet_format_of(built.model, pages[far].sheet_format), pins.x, pins.y)
        assert t.text == position_at(built.model, None, pages[page], pages[far], FrameCell(column=cell[0], row=cell[1]))  # the far end stands there
    links = frozenset(t.link for t in places if t.link)
    assert len(links) == len(places)
    assert links <= {a.label for p in layout_of(built.model, Page) for a in page_anchors(built.model, next(iter(documents(built.model))), p, links)}
