"""`left_out`: what a SYSTEM document that keeps `named_unit`, `named` and `strip` drops, one name per class (SDP-R2B, R6404)."""

from decimal import Decimal

import pytest
from _model_build_cover import SYSTEM_PAGES
from cable_drawing_builders import cable as cable_item
from plant import Plant

from fransys_model.derive.cable_drawing import block_cables
from fransys_model.derive.core_list import core_list_rows_of
from fransys_model.derive.document_scope import document_scope
from fransys_model.derive.drawn_wires import block_wires
from fransys_model.derive.left_out import left_out
from fransys_model.kernel import make_id
from fransys_model.vocab import Document, FunctionKind, HarnessFacet
from fransys_model.vocab.facets import WireFacet

_CABLES = {  # each cable's core ends: an item, "~item" a plug of the cable mated with it, "?" an unmated plug
    "both_ends_kept": ("named", "terminal"),
    "one_end_dropped": ("named", "unnamed"),
    "strip_to_a_dropped_part": ("terminal", "unnamed"),
    "open_from_a_kept_part": ("named", "?"),
    "open_from_a_dropped_part": ("unnamed", "?"),
    "plugged_into_kept_parts": ("~named", "~in_named_unit"),
    "plugged_into_one_dropped_part": ("~named", "~unnamed"),
    "with_no_core": (),
}
_GONE = [
    "unit",
    "unnamed",
    "unwired",
    "one_end_dropped",
    "strip_to_a_dropped_part",
    "open_from_a_dropped_part",
    "plugged_into_one_dropped_part",
    "with_no_core",
    "harness_cable_dropped",
    "harness_wired_to_a_dropped_part",
    "harness_with_no_wire",
    "potential_on_dropped_parts",
]
_KEPT = [
    "named_unit",
    "in_named_unit",
    "named",
    "strip",
    "both_ends_kept",
    "open_from_a_kept_part",
    "plugged_into_kept_parts",
    "harness_with_a_loose_wire_and_cables",
    "harness_cable_kept",
    "harness_wired_between_kept_parts",
    "potential_partly_kept",
]


class _Design(Plant):
    def __init__(self):
        super().__init__()
        self.ids = {}

    def new(self, name, **kwargs):
        kwargs.setdefault("designation", f"A{100 + len(self.ids)}")
        self.ids[name] = self.item(name, **kwargs)
        return self.ids[name]

    def point(self, name, kind=FunctionKind.GENERIC):
        """A port on a new function of item `name`, and that function."""
        function = self.function(self.ids[name], f"f{len(self.records)}", kind=kind)
        return self.port(function, "1"), function

    def end(self, spec, holder, key):
        """The end `spec` of `_CABLES`, its plug (if any) a child of `holder` called `key`."""
        if spec[0] not in "~?":
            return self.point(spec)[0]
        self.new(key, parent=holder)
        port, function = self.point(key, FunctionKind.CONNECTOR)
        if spec[0] == "~":
            self.mate(function, self.point(spec[1:], FunctionKind.CONNECTOR)[1], key=key)
        return port

    def cable(self, name, ends, parent=None, tag=None):
        self.ids[name] = cable_item(self, name, tag or name, parent=parent)
        if ends:
            a, b = (self.end(spec, self.ids[name], f"{name}{n}") for n, spec in enumerate(ends))
            self.core(a, b, key=name, carrier=self.ids[name])

    def harness(self, name):
        self.add(HarnessFacet(id=make_id(HarnessFacet, (name,)), key=(name,), subject=self.new(name)))
        return self.ids[name]


def _design():
    p = _Design()
    ids = p.ids
    ids["named_unit"], ids["unit"] = p.unit("U1", tag="U1"), p.unit("U2", tag="U2")
    p.new("in_named_unit", unit=ids["named_unit"])
    for name in ("named", "strip", "unnamed", "unwired"):
        p.new(name)
    p.new("terminal", parent=ids["strip"])
    for name, ends in _CABLES.items():
        p.cable(name, ends)
    loom = p.harness("harness_with_a_loose_wire_and_cables")
    p.cable("harness_cable_kept", ("named", "in_named_unit"), parent=loom)
    p.cable("harness_cable_dropped", ("named", "unnamed"), parent=loom)
    p.wire(p.end("~named", loom, "loose"), p.point("unnamed")[0], key="loose")
    for name, far in (("harness_wired_between_kept_parts", "~in_named_unit"), ("harness_wired_to_a_dropped_part", "unnamed")):
        holder = p.harness(name)
        wire = p.wire(p.end("~named", holder, f"{name}a"), p.end(far, holder, f"{name}b"), key=name)
        p.add(
            WireFacet(
                id=make_id(WireFacet, (name,)), key=(name,), subject=wire, colour="RD", cross_section_mm2=Decimal(1), length_mm=None, label=None
            )
        )
    p.harness("harness_with_no_wire")
    for name, other, potential in (("potential_on_dropped_parts", "unwired", "24V"), ("potential_partly_kept", "named", "0V")):
        ids[name] = p.net(name, (p.point("unnamed")[0], p.point(other)[0]), potential=potential, name=potential)
    k, unit, named = ("k",), (ids["named_unit"],), (ids["named"], ids["strip"])
    record = Document(
        id=make_id(Document, k), key=k, name=k[-1], pages=SYSTEM_PAGES, location=None, cover="", notes=None, keep_units=unit, keep_items=named
    )
    p.add(record)
    model = p.model()
    return ids, left_out(model, record.id), document_scope(model, record.id)


@pytest.fixture(scope="module")
def dropped():
    return _design()


@pytest.mark.parametrize("name", _GONE + _KEPT)
def test_what_a_keep_document_drops(dropped, name):
    ids, got, _ = dropped
    assert (ids[name] in got.units | got.items | got.potentials) is (name in _GONE)
    assert (ids[name] in got.cables) is (name in _GONE and name in (*_CABLES, "harness_cable_dropped"))


def test_a_keep_documents_harnesses_are_the_systems_less_what_it_drops(dropped):
    ids, _, scope = dropped
    kept, gone = ids["harness_wired_between_kept_parts"], ids["harness_wired_to_a_dropped_part"]
    assert (kept in scope.harnesses, gone in scope.harnesses) == (True, False)


def test_a_kept_harness_draws_only_what_is_kept():
    p = _Design()
    p.new("named", designation="A1")
    p.new("unnamed", designation="A2")
    loom = p.new("loom", designation="H1")
    p.add(HarnessFacet(id=make_id(HarnessFacet, ("loom",)), key=("loom",), subject=loom))
    p.cable("kept", ("named", "?"), parent=loom, tag="W1")
    p.cable("dropped", ("unnamed", "?"), parent=loom, tag="W2")
    p.new("loose", parent=loom, designation="X1")
    plug, mated = p.point("loose", FunctionKind.CONNECTOR)
    p.mate(mated, p.point("named", FunctionKind.CONNECTOR)[1], key="loose")
    wire = p.wire(plug, p.point("unnamed")[0], key="loose")
    p.add(WireFacet(id=make_id(WireFacet, ("w",)), key=("w",), subject=wire, colour="RD", cross_section_mm2=Decimal(1), length_mm=None, label=None))
    k, named = ("k",), (p.ids["named"],)
    record = Document(id=make_id(Document, k), key=k, name=k[-1], pages=SYSTEM_PAGES, location=None, cover="", notes=None, keep_items=named)
    p.add(record)
    model = p.model()
    reading = document_scope(model, record.id).unit  # R3 passes the keep reading here
    assert [cable.cable for cable in block_cables(model, loom, reading)] == [p.ids["kept"]]
    assert block_wires(model, loom, reading) == ()


def test_a_kept_harness_lists_only_its_kept_wires():
    p = _Design()
    for name in ("named", "also_named", "unnamed"):
        p.new(name)
    loom = p.harness("loom")
    for colour, far in (("RD", "~also_named"), ("BU", "unnamed")):
        wire = p.wire(p.end("~named", loom, f"{colour}a"), p.end(far, loom, f"{colour}b"), key=colour)
        p.add(
            WireFacet(
                id=make_id(WireFacet, (colour,)), key=(colour,), subject=wire, colour=colour, cross_section_mm2=Decimal(1), length_mm=None, label=None
            )
        )
    k, kept = ("k",), (p.ids["named"], p.ids["also_named"], loom)
    record = Document(id=make_id(Document, k), key=k, name=k[-1], pages=SYSTEM_PAGES, location=None, cover="", notes=None, keep_items=kept)
    p.add(record)
    rows = core_list_rows_of(model := p.model(), set(), document_scope(model, record.id).harnesses)
    assert [row.colour.split()[0] for row in rows] == ["RD"]
