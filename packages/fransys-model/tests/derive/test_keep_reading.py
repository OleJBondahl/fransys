"""A document that keeps U1, U2 and B1 draws and lists only what it keeps (SDP-R2B); the unnamed X9 joins U1 and U2."""

from typing import NamedTuple

import fransys as fr
import pytest
from _factory import built
from _model_build_cover import SYSTEM_PAGES

from electrical_symbols import LIBRARY
from fransys_layout.engines.diagram.read import read_diagrams, read_findings
from fransys_model.derive import diagram_readings, document_reading
from fransys_model.derive.block_diagram import diagram_facts, diagram_lines
from fransys_model.derive.document_scope import document_bom_lines, document_scope
from fransys_model.derive.page_presets import document_page_kinds
from fransys_model.kernel import Origin, freeze, make_id, merge
from fransys_model.vocab import Document, PageKind
from fransys_model.vocab.tables import items, units


class Io(NamedTuple):
    J1: fr.Device


@fr.unit("demo-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="XX")
def _box(d):
    return Io(J1=d.device("J1", "DEMO-CONN-2P", interface=True))


@pytest.fixture(scope="module")
def kept():
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="XX")
    d.revision(1, date="2026-01-01", text="first", created="XX")
    u1, u2 = d.add(_box, "U1").J1, d.add(_box, "U2").J1
    b1, x9 = d.device("B1", "DEMO-CONN-2P"), d.device("X9", "DEMO-CONN-2P")
    for tag, a, b in (("W1", u1.x1[1], x9.x1[1]), ("W2", x9.x1[2], u2.x1[1]), ("W3", u1.x1[2], b1.x1[1])):
        d.cable(tag, "DEMO-CBL-4G1.5").core(1, a, b)
    fr.series(b1.x1[2], u2.x1[2])  # a loose wire: the system reading alone reports it
    model = built(d).model
    keep_items = tuple(i for i, record in items(model).items() if record.key == ("B1",))
    record = Document(
        id=make_id(Document, ("keep",)),
        key=("keep",),
        name="keep",
        pages=SYSTEM_PAGES,
        location=None,
        cover="x",
        notes=None,
        keep_units=tuple(units(model)),
        keep_items=keep_items,
    )
    draft = merge(model)
    draft.add(record, origin=Origin(file="probe", line=1, note="keep"))
    return freeze(draft), record.id


def test_the_reading_is_the_document_and_it_has_no_schematic(kept):
    model, document = kept
    assert document_reading(model, document) == (document,)
    assert diagram_readings(model)[-1] == document
    assert PageKind.SCHEMATIC not in document_page_kinds(model, document)
    assert PageKind.BLOCK_DIAGRAM in document_page_kinds(model, document)


def test_it_lists_only_the_kept_cable_and_parts(kept):
    model, document = kept
    assert [line.designation for line in diagram_lines(model, document)] == ["-W3"]
    assert [cable.designation for cable in document_scope(model, document).cables] == ["-W3"]
    listed = {name for line in document_bom_lines(model, document) for name in line.designations}
    assert listed == {"-U1", "-U2", "-B1", "-W3"}


def test_the_layout_places_it_and_repeats_no_finding(kept):
    model, document = kept
    assert document in [facts.scope for facts in read_diagrams(model, LIBRARY)]
    assert diagram_facts(model, document) == ()
    assert len(read_findings(model)) == len(set(read_findings(model)))
