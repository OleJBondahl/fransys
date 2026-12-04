"""Tests: every finding code of `check_structure`, firing and not firing."""

import dataclasses
import importlib
import pkgutil
from decimal import Decimal
from typing import Any

import pytest
from plant import Plant

import fransys_model.vocab as vocab_package
from fransys_model.checks.scaling import SCALING_NOT_ANALOGUE, SCALING_RANGE_INVALID, check_scaling
from fransys_model.checks.structure import (
    ASPECT_CROSS_PARENT,
    check_structure,
)
from fransys_model.checks.terminal_point_capacity import POINT_OVERFILLED, check_terminal_point_capacity
from fransys_model.checks.terminal_two_pins import TERMINAL_MORE_THAN_TWO_PINS, check_terminal_two_pins
from fransys_model.elecdef import Connection, Signal
from fransys_model.kernel import Draft, Finding, FreezeError, Id, Model, Origin, Severity, freeze, make_id
from fransys_model.vocab import Aspect, ConductorKind, FunctionKind, PartCategory, PortBoundary
from fransys_model.vocab.aspects import AspectNode, Placement
from fransys_model.vocab.connectivity import Conductor
from fransys_model.vocab.core import Function, Item, Port, Unit
from fransys_model.vocab.facets import BlockFacet, ScalingFacet
from fransys_model.vocab.facets.plc import PlcRequestFacet
from fransys_model.vocab.templates import FunctionTemplate, Part

_ORIGIN = Origin(file="test_structure_findings.py", line=1, note="fixture")


def _freeze(*records: Any) -> Model:
    draft = Draft()
    draft.extend(records, origin=_ORIGIN)
    return freeze(draft)


def _node(key: str, aspect: Aspect = Aspect.LOCATION, *, parent: str | None = None) -> AspectNode:
    return AspectNode(
        id=make_id(AspectNode, (key,)),
        key=(key,),
        aspect=aspect,
        parent=None if parent is None else make_id(AspectNode, (parent,)),
        label=key.upper(),
        description="Invented",
    )


def _item(key: str, *, parent: str | None = None) -> Item:
    return Item(
        id=make_id(Item, (key,)),
        key=(key,),
        part=None,
        parent=None if parent is None else make_id(Item, (parent,)),
        position=None,
        tag=None,
        description="Invented",
    )


def _place(item: Item, node: AspectNode, key: str) -> Placement:
    return Placement(id=make_id(Placement, (key,)), key=(key,), item=item.id, node=node.id)


def _of(model: Model, code: str) -> list[Finding]:
    return [f for f in check_structure(model) if f.code == code]


def _ids(*records: Any) -> tuple[Id[Any], ...]:
    return tuple(sorted(record.id for record in records))


# ---- parent cycles are refused at freeze -----------------------------------------------------


def _refused_text(*records: Any) -> str:
    with pytest.raises(FreezeError) as excinfo:
        _freeze(*records)
    (error,) = excinfo.value.errors
    return str(error)


def test_two_aspect_nodes_that_are_each_others_parent_are_refused_naming_both() -> None:
    text = _refused_text(_node("a", parent="b"), _node("b", parent="a"))
    assert "aspect_node a" in text
    assert "aspect_node b" in text
    assert "does not lead back to itself" in text


def test_two_items_that_are_each_others_parent_are_refused_naming_both() -> None:
    text = _refused_text(_item("a", parent="b"), _item("b", parent="a"))
    assert "item a" in text
    assert "item b" in text
    assert "does not lead back to itself" in text


def test_two_units_that_are_each_others_parent_are_refused_naming_both() -> None:
    plant = Plant()
    plant.unit("a", parent=make_id(Unit, ("b",)))
    plant.unit("b", parent=make_id(Unit, ("a",)))
    with pytest.raises(FreezeError) as excinfo:
        plant.model()
    (error,) = excinfo.value.errors
    assert "unit a" in str(error)
    assert "unit b" in str(error)
    assert "does not lead back to itself" in str(error)


def test_a_node_parented_under_another_aspect_is_one_error_naming_both() -> None:
    parent = _node("p", Aspect.LOCATION)
    child = _node("c", Aspect.FUNCTION, parent="p")
    (finding,) = _of(_freeze(parent, child), ASPECT_CROSS_PARENT)
    assert finding.subjects == _ids(parent, child)
    assert finding.message == "function node C is parented under location node P"


def test_the_record_types_with_an_id_parent_are_the_trees_freeze_checks_for_cycles() -> None:
    """A new record type with a `parent` Id is a new tree: freeze's cycle refusal must cover it (R4493.3 (a))."""
    modules = [importlib.import_module(m.name) for m in pkgutil.walk_packages(vocab_package.__path__, "fransys_model.vocab.")]
    found = {
        cls
        for module in modules
        for cls in vars(module).values()
        if isinstance(cls, type)
        and cls.__module__ == module.__name__
        and dataclasses.is_dataclass(cls)
        and any(f.name == "parent" and "Id[" in str(f.type) for f in dataclasses.fields(cls))
    }
    assert found == {Unit, Item, AspectNode}


# ---- PLACEMENT_DUPLICATE ------------------------------------------------------------------


# ---- the shape of the result --------------------------------------------------------------


def _terminal(pins: int) -> Model:
    item = _item("x1")
    function = Function(id=make_id(Function, ("x1", "t")), key=("x1", "t"), item=item.id, template=None, name="t", kind=FunctionKind.TERMINAL)
    ports = [
        Port(
            id=make_id(Port, ("x1", "t", str(n))),
            key=("x1", "t", str(n)),
            function=function.id,
            template=None,
            name=str(n),
            boundary=PortBoundary.GENERIC,
        )
        for n in range(pins)
    ]
    return _freeze(item, function, *ports)


def test_a_terminal_with_three_ports_is_refused_with_its_fix_and_two_ports_pass() -> None:
    (finding,) = check_terminal_two_pins(_terminal(3))
    assert (finding.code, finding.severity) == (TERMINAL_MORE_THAN_TWO_PINS, Severity.ERROR)
    assert "has 3 ports" in finding.message
    assert "use a two-pin terminal part" in finding.message
    assert check_terminal_two_pins(_terminal(2)) == ()


# ---- POINT_OVERFILLED (R1266, R1268) ---------------------------------------------


def _port(owner: Function, name: str) -> Port:
    key = (*owner.key, name)
    return Port(id=make_id(Port, key), key=key, function=owner.id, template=None, name=name, boundary=PortBoundary.GENERIC)


def _wired_terminal(per_clamp: int | None, wires: int, kind: ConductorKind = ConductorKind.WIRE) -> Model:
    """A terminal `x1` whose external port takes `wires` conductors of `kind` from a device; `per_clamp` is its part's `Connection`."""
    item, device = _item("x1"), _item("k1")
    part = Part(
        id=make_id(Part, ("p",)), key=("p",), mpn="P", manufacturer="M", description="Invented", category=PartCategory.TERMINAL, class_code="X"
    )
    template = FunctionTemplate(id=make_id(FunctionTemplate, ("p", "t")), key=("p", "t"), part=part.id, name="t", kind=FunctionKind.TERMINAL)
    function = Function(
        id=make_id(Function, ("x1", "t")),
        key=("x1", "t"),
        item=item.id,
        template=template.id,
        name="t",
        kind=FunctionKind.TERMINAL,
    )
    other = Function(id=make_id(Function, ("k1", "f")), key=("k1", "f"), item=device.id, template=None, name="f", kind=FunctionKind.GENERIC)

    external, pins = _port(function, "external"), [_port(other, str(n)) for n in range(wires)]
    conductors = [
        Conductor(id=make_id(Conductor, ("c", pin.name)), key=("c", pin.name), a=pin.id, b=external.id, kind=kind, carrier=None) for pin in pins
    ]
    facets = []
    if per_clamp is not None:
        key = ("p", "t", "connection")
        facets = [BlockFacet(id=make_id(BlockFacet, key), key=key, subject=template.id, block=Connection(conductors_per_clamp=per_clamp))]
    return _freeze(item, device, part, template, function, other, _port(function, "internal"), external, *pins, *conductors, *facets)


@pytest.mark.rule("CONDUCTORS-PER-POINT")
def test_two_wires_on_a_plain_terminal_point_are_refused_and_on_a_twin_are_clean() -> None:
    (finding,) = check_terminal_point_capacity(_wired_terminal(None, 2))
    assert (finding.code, finding.severity) == (POINT_OVERFILLED, Severity.ERROR)
    assert "'external'" in finding.message
    assert "has 2 conductors but its part takes 1" in finding.message
    assert "loop through a terminal" in finding.fix
    assert check_terminal_point_capacity(_wired_terminal(2, 2)) == ()
    assert [f.code for f in check_terminal_point_capacity(_wired_terminal(2, 3))] == [POINT_OVERFILLED]


def test_a_bridge_counts_no_conductor_on_a_terminal_point() -> None:
    assert check_terminal_point_capacity(_wired_terminal(None, 2, ConductorKind.JUMPER)) == ()


def _wired_device_pin(wires: int) -> Model:
    """A part-less device `k1` whose pin `p` takes `wires` conductors, one from each pin of device `k2`."""
    sink, source = _item("k1"), _item("k2")
    target = Function(id=make_id(Function, ("k1", "f")), key=("k1", "f"), item=sink.id, template=None, name="f", kind=FunctionKind.GENERIC)
    origin = Function(id=make_id(Function, ("k2", "f")), key=("k2", "f"), item=source.id, template=None, name="f", kind=FunctionKind.GENERIC)

    pin, pins = _port(target, "p"), [_port(origin, str(n)) for n in range(wires)]
    wired = [
        Conductor(id=make_id(Conductor, ("c", q.name)), key=("c", q.name), a=q.id, b=pin.id, kind=ConductorKind.WIRE, carrier=None) for q in pins
    ]
    return _freeze(sink, source, target, origin, pin, *pins, *wired)


def test_a_device_pin_takes_two_conductors_by_default_and_refuses_a_third() -> None:
    """The device-pin default of 2 (R4279, R4280): the least a parallel chain needs, in and out on a middle pin."""
    assert check_terminal_point_capacity(_wired_device_pin(2)) == ()
    (finding,) = check_terminal_point_capacity(_wired_device_pin(3))
    assert (finding.code, "has 3 conductors but its part takes 2" in finding.message) == (POINT_OVERFILLED, True)


# ---- SCALING_* (R1753, model-0425) --------------------------------------------------------


def _scaled(signal: Signal | None, *, unit: str | None = "%", raw: tuple[int, int] = (4, 20), eng: tuple[str, str] = ("0", "100")) -> Model:
    item = _item("b1")
    function = Function(id=make_id(Function, ("b1", "f")), key=("b1", "f"), item=item.id, template=None, name="f", kind=FunctionKind.GENERIC)
    scale = ScalingFacet(
        id=make_id(ScalingFacet, ("b1", "f", "scaling")),
        key=("b1", "f", "scaling"),
        subject=function.id,
        unit=unit,
        raw_min=raw[0],
        raw_max=raw[1],
        eng_min=Decimal(eng[0]),
        eng_max=Decimal(eng[1]),
    )
    request = (
        []
        if signal is None
        else [
            PlcRequestFacet(
                id=make_id(PlcRequestFacet, ("b1", "f", "request")),
                key=("b1", "f", "request"),
                subject=function.id,
                signal=signal,
                signal_name="x",
            )
        ]
    )
    return _freeze(item, function, scale, *request)


def _scaling_codes(model: Model) -> list[str]:
    return [f.code for f in check_scaling(model)]


def test_a_scaled_analogue_channel_with_an_ordered_range_and_a_unit_passes() -> None:
    assert check_scaling(_scaled(Signal.AI_CURRENT)) == ()


def test_an_eng_or_raw_range_that_is_not_low_to_high_is_refused_with_its_fix() -> None:
    cases: tuple[dict[str, Any], ...] = ({"eng": ("100", "0")}, {"eng": ("5", "5")}, {"raw": (20, 4)})
    for kwargs in cases:
        (found,) = check_scaling(_scaled(Signal.AI_CURRENT, **kwargs))
        assert (found.code, found.severity) == (SCALING_RANGE_INVALID, Severity.ERROR)
        assert "write the low value first" in found.message


def test_a_scaled_digital_or_requestless_function_is_not_analogue() -> None:
    for signal in (Signal.DI, Signal.DO, Signal.RELAY, None):
        assert _scaling_codes(_scaled(signal)) == [SCALING_NOT_ANALOGUE]
    assert "request it with fr.AI" in next(iter(check_scaling(_scaled(None)))).message


def test_every_analogue_signal_passes_and_a_scale_with_no_unit_does_too() -> None:
    assert _scaling_codes(_scaled(Signal.AI_CURRENT, unit=None)) == []
    assert all(_scaling_codes(_scaled(s)) == [] for s in (Signal.AI_VOLTAGE, Signal.AO_CURRENT, Signal.RTD))
