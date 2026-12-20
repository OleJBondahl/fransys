"""Field case: a lamp wired to pin 1 of a board unit's connector, the board drawn on its own pages.
The bug (KI-1075): a cut stub names its far pin but not the page and cell it is drawn at, so the reader cannot find it.
Open: the placed form `-U2-X1:1 p<page>:<cell>` ends each stub line."""

import re

from test_black_box_prints_no_instance_tag import _container_texts

from fransys_model.derive.stub_text import off_stub_text
from fransys_model.layout import LinkMarker, StarKind, layout_of

_PLACED = re.compile(r" p\d+:\S+$")


def test_every_cut_stub_line_ends_with_the_page_and_cell_of_its_far_end() -> None:
    model, _ = _container_texts()
    lines = [line for m in layout_of(model, LinkMarker).values() if m.star is StarKind.OFF for line in off_stub_text(model, m)]
    assert lines
    assert [line for line in lines if not _PLACED.search(line)] == []
