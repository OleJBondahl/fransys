"""A keypad's two headers stand on two pages of the panel that wires them: each stand prints where its own pins stand (NESTED-PIN-CELL)."""

from collections import Counter

import fransys as fr
import test_a_tag_at_a_pin_wired_on_to_a_keypad_header_names_the_far_pin as case
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document

from fransys_model.derive.page_nav import page_anchors
from fransys_model.layout import Page, layout_of


@fr.unit("panel", revision=1, interface_version=1, date="2026-12-22", text="Panel", by="XX")
def _panel(u: fr.Design):
    return case._panel(u, ())


def test_a_header_split_over_two_pages_draws_every_end() -> None:
    d = fr.design("demo_parts")
    d.add(_panel, "U2")
    built = fr.build(d, unit_document("panel"))
    assert Counter(f.code for f in built.findings)["CONNECTION_NOT_DRAWN"] == 0
    places = [t for page in drawn_pages(built.model).values() for t in page.texts if t.kind == "WHERE"]
    assert sorted(t.text for t in places) == ["p2:2A", "p2:3B", "p3:3A", "p3:6A"]  # the cell of the pins, not of the header's first box
    links = frozenset(t.link for t in places if t.link)
    assert len(links) == len(places)
    assert links <= {a.label for p in layout_of(built.model, Page) for a in page_anchors(built.model, p, links)}
