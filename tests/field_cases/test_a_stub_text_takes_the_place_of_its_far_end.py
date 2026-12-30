"""Field case: the placed form of a stub's text (KI-1075, R5820): `stub_texts` puts the place it is given on the line under each name."""

from test_black_box_prints_no_instance_tag import _container_texts

from fransys_model.derive import stub_texts
from fransys_model.derive.document_sets import set_context
from fransys_model.layout import DrawingSet, LinkMarker, Page, StarKind, layout_of
from fransys_model.vocab import terminals


def test_each_name_has_its_place_under_it_and_none_leaves_the_text_as_it_was() -> None:
    model, _ = _container_texts()
    marker = next(m for m in layout_of(model, LinkMarker).values() if m.star is StarKind.OFF and m.pairs)
    unit = set_context(layout_of(model, DrawingSet)[layout_of(model, Page)[marker.page].drawing_set])
    ends = [(pair.port, pair.far, pair.carrier) for pair in marker.pairs]
    plain = stub_texts(model, unit, ends, north=False)
    placed = stub_texts(model, unit, ends, north=False, places=([f"p{n}:B2" for n in range(len(ends))], False))
    assert stub_texts(model, unit, ends, north=False, places=((), False)) == plain
    assert placed == tuple(text for n, line in enumerate(plain) for text in (line, f"p{n}:B2"))


def test_two_ends_that_differ_only_in_the_near_port_print_one_line() -> None:
    model, _ = _container_texts()
    marker = next(m for m in layout_of(model, LinkMarker).values() if m.star is StarKind.OFF and m.pairs)
    unit = set_context(layout_of(model, DrawingSet)[layout_of(model, Page)[marker.page].drawing_set])
    pair = marker.pairs[0]
    other = next(t for t in terminals(model) if t != pair.port)
    ends = [(port, pair.far, pair.carrier) for port in (pair.port, other)]
    assert len(stub_texts(model, unit, ends, north=False)) == 1
