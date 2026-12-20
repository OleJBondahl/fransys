"""Field case: the placed form of a stub's text (KI-1075, R5820): `stub_texts` ends each line with the place it is given."""

from test_black_box_prints_no_instance_tag import _container_texts

from fransys_model.derive import stub_texts
from fransys_model.derive.document_sets import set_context
from fransys_model.layout import DrawingSet, LinkMarker, Page, StarKind, layout_of


def test_each_line_ends_with_its_place_and_none_leaves_the_text_as_it_was() -> None:
    model, _ = _container_texts()
    marker = next(m for m in layout_of(model, LinkMarker).values() if m.star is StarKind.OFF and m.pairs)
    unit = set_context(layout_of(model, DrawingSet)[layout_of(model, Page)[marker.page].drawing_set])
    ends = [(pair.port, pair.far, pair.carrier) for pair in marker.pairs]
    plain = stub_texts(model, unit, ends, north=False)
    placed = stub_texts(model, unit, ends, north=False, places=[f"p{n}:B2" for n in range(len(ends))])
    assert stub_texts(model, unit, ends, north=False, places=()) == plain
    assert placed == tuple(f"{line} p{n}:B2" for n, line in enumerate(plain))
