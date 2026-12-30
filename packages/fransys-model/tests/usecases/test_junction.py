"""A junction is an item kind (decision 0487-R): no tag, no part, one terminal that prints as `• ` and its pin."""

import pytest
from cabinet import build_cabinet
from derive_helpers import with_house
from kit import Kit

from fransys_model.checks.part_conformance import check_part_conformance
from fransys_model.derive import ItemKind, item_kind
from fransys_model.derive.texts.context import PrintContext
from fransys_model.derive.texts.end_text import FAR_END, end_text
from fransys_model.derive.wire_list import wire_rows
from fransys_model.kernel import freeze
from fransys_model.refdef import level_of
from fransys_model.vocab import Aspect
from fransys_model.vocab.tables import functions, items, junctions, terminals


@pytest.mark.rule("WIRE-LIST-ROWS")
def test_a_junction_item_has_no_tag_no_part_and_prints_the_dot_sign_and_its_pin() -> None:
    """The record makes its item a JUNCTION, other items stay what they were, and its terminal prints `• ` and the pin."""
    draft = build_cabinet()
    cabinet = freeze(draft)
    (fuse,) = (i for i, record in items(cabinet).items() if record.tag == level_of(Aspect.PRODUCT, "F1"))
    pin = next(p for p, record in terminals(cabinet).items() if functions(cabinet)[record.function].item == fuse)
    kit = Kit("tests/usecases/test_junction.py")
    kit.draft = draft
    terminal = kit.junction(("j",), pin)
    model = freeze(draft)
    (junction,) = junctions(model).values()
    assert (items(model)[junction.item].tag, items(model)[junction.item].part) == (None, None)
    assert item_kind(model, junction.item) is ItemKind.JUNCTION
    assert item_kind(model, fuse) is ItemKind.DEVICE
    assert not [f for f in check_part_conformance(model) if junction.item in f.subjects]
    printed = end_text(model, pin, FAR_END, PrintContext())
    assert printed
    assert end_text(model, terminal, FAR_END, PrintContext()) == f"\N{BULLET} {printed}"


@pytest.mark.rule("WIRE-LIST-ROWS")
def test_every_wire_row_end_on_a_junction_prints_the_dot_sign_and_the_pin() -> None:
    """Two wires land on one junction: each row prints `• ` and the joined pin, never the junction item's own words."""
    draft = build_cabinet()
    cabinet = freeze(draft)
    (fuse,) = (i for i, record in items(cabinet).items() if record.tag == level_of(Aspect.PRODUCT, "F1"))
    pins = [p for p, record in terminals(cabinet).items() if functions(cabinet)[record.function].item == fuse]
    others = [p for p, record in terminals(cabinet).items() if functions(cabinet)[record.function].item != fuse]
    kit = Kit("tests/usecases/test_junction.py")
    kit.draft = draft
    junction = kit.junction(("j",), pins[0])
    wires = {kit.wire(junction, others[0], ("jw1",)), kit.wire(others[1], junction, ("jw2",))}
    model = with_house(freeze(draft))
    dot = f"\N{BULLET} {end_text(model, pins[0], FAR_END, PrintContext())}"
    rows = [row for row in wire_rows(model) if row.conductor in wires]
    assert len(rows) == 2
    for row in rows:
        ends = [row.from_, row.to]
        assert [end for end in ends if end.startswith("\N{BULLET}")] == [dot]
