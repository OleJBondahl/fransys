"""Tests: `check_plc_wiring`, a binding against the wiring (decision model-0068)."""

from typing import TYPE_CHECKING

import pytest
from plant import Plant
from query_builders import make_channels

from fransys_model.checks.plc import PLC_SIGNAL_NAME_TWICE, SIGNAL_MISMATCH, check_plc_names, check_plc_wiring, check_signal_wiring
from fransys_model.derive.facts.roles import function_channels, function_signals
from fransys_model.elecdef import LinkKind, Signal
from fransys_model.kernel import Id, Severity, make_id, natural_join
from fransys_model.vocab.enums import FunctionKind, PartCategory
from fransys_model.vocab.facets.plc import PlcBindingFacet, PlcChannelFacet, PlcRequestFacet
from fransys_model.vocab.facets.signal import SignalFacet
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import facets_of, functions
from fransys_model.vocab.templates import FunctionTemplate, Part

if TYPE_CHECKING:
    from fransys_model.kernel import Model
    from fransys_model.vocab.core import Function, Item, Port


def _channel(plant: Plant, name: str) -> tuple[Id[Function], Id[Port]]:
    """A one-channel DI module and its channel function's pin."""
    (channel,) = make_channels(plant, name, None, (Signal.DI,))
    return channel, plant.port(channel, "1")


def _bare_request(plant: Plant, name: str) -> Id[Function]:
    """A DI request function with no port."""
    function = plant.function(plant.item(name), "fn")
    plant.add(
        PlcRequestFacet(
            id=make_id(PlcRequestFacet, (name, "request")),
            key=(name, "request"),
            subject=function,
            signal=Signal.DI,
            signal_name=name,
        )
    )
    return function


def _request(plant: Plant, name: str) -> tuple[Id[Function], Id[Port]]:
    """A DI request function and its pin."""
    function = _bare_request(plant, name)
    return function, plant.port(function, "1")


def _bind(plant: Plant, request: Id[Function], channel: Id[Function]) -> Id[PlcBindingFacet]:
    binding = PlcBindingFacet(
        id=make_id(PlcBindingFacet, ("bind", request.value)),
        key=("bind", request.value),
        subject=request,
        channel=channel,
    )
    plant.add(binding)
    return binding.id


def _terminal(plant: Plant) -> tuple[Id[Port], Id[Port]]:
    """A terminal whose internal and external ports a conductive link joins."""
    part, template, pin1, pin2 = plant.relay_part()
    plant.link(pin1, pin2, LinkKind.CONDUCTIVE)
    function = plant.function(plant.item("x1", part=part.id), "fn", template=template.id)
    return (
        plant.port(function, "1", template=pin1.id),
        plant.port(function, "2", template=pin2.id),
    )


def test_several_wired_devices_are_sorted_and_joined_with_a_comma() -> None:
    """The message names both devices and the channel by reference, never by key."""
    plant = Plant()
    bound, bound_pin = _channel(plant, "mod-a")
    request, _ = _request(plant, "sensor")
    fn_z, pin_z = _request(plant, "z")
    fn_y, pin_y = _request(plant, "y")
    _bind(plant, request, bound)
    plant.wire(bound_pin, pin_z, key="w-z")
    plant.wire(bound_pin, pin_y, key="w-y")
    (finding,) = check_plc_wiring(plant.model())
    assert finding.message == (f"channel {ref(bound)} is wired to {natural_join([ref(fn_y), ref(fn_z)])} but bound to request {ref(request)}")
    assert "/" not in finding.message


def _named_request(plant: Plant, key: str, name: str | None, *, signal: Signal | None = Signal.DI) -> Id[Function]:
    """A function with a `plc_request`: a device's (a `signal`) or a spare channel's settings (`signal=None`)."""
    function = plant.function(plant.item(key, designation=key.upper()), "fn")
    plant.add(PlcRequestFacet(id=make_id(PlcRequestFacet, (key, "request")), key=(key, "request"), subject=function, signal=signal, signal_name=name))
    return function


def _bound_in(plant: Plant, rack: Id[Item], key: str, name: str, *, spares: tuple[str, ...] = ()) -> Id[Function]:
    """A device named `name`, bound to channel `1` of a DI module under `rack`; one spare channel per label of `spares` follows."""
    part = Part(
        id=make_id(Part, (key, "part")),
        key=(key, "part"),
        mpn=f"EXAMPLE-{key}",
        manufacturer="Example Co",
        description="Invented",
        category=PartCategory.PLC_MODULE,
        class_code="A",
    )
    plant.add(part)
    module = plant.item(key, parent=rack, part=part.id, designation=f"A{key}")
    channels = []
    for number, pin in enumerate(("1", *spares), start=1):
        tkey = (key, f"ch{number}")
        template = FunctionTemplate(id=make_id(FunctionTemplate, tkey), key=tkey, part=part.id, name=f"ch{number}", kind=FunctionKind.PLC_CHANNEL)
        facet = PlcChannelFacet(id=make_id(PlcChannelFacet, (*tkey, "f")), key=(*tkey, "f"), subject=template.id, signal=Signal.DI, channel=number)
        plant.add(template, facet)
        channels.append(plant.function(module, f"ch{number}", template=template.id))
        plant.port(channels[-1], pin)
    device = _named_request(plant, f"dev-{key}", name)
    _bind(plant, device, channels[0])
    return device


def _channel_of(model: Model, device: Id[Function]) -> Id[Function]:
    return {b.subject: b.channel for b in facets_of(model, PlcBindingFacet).values()}[device]


def test_two_devices_of_one_controller_with_one_signal_name_are_refused_naming_both() -> None:
    plant = Plant()
    rack = plant.item("rack")
    first, second = _bound_in(plant, rack, "a", "Door"), _bound_in(plant, rack, "b", "Door")
    (found,) = check_plc_names(plant.model())
    assert (found.code, found.severity) == (PLC_SIGNAL_NAME_TWICE, Severity.ERROR)
    model = plant.model()
    for device in (first, second):
        channel = _channel_of(model, device)
        assert f"channel {ref(channel)} of module {ref(functions(model)[channel].item)}" in found.message
    assert "rename one with .plc(signal, name)" in found.message


def test_two_signal_names_that_are_one_cdp_name_are_refused() -> None:
    plant = Plant()
    rack = plant.item("rack")
    _bound_in(plant, rack, "a", "Door")
    _bound_in(plant, rack, "b", "Door!")
    (found,) = check_plc_names(plant.model())
    assert (found.code, found.severity) == (PLC_SIGNAL_NAME_TWICE, Severity.ERROR)
    assert "'Door' for CDP" in found.message


def test_a_bound_signal_name_that_is_empty_for_cdp_is_refused_naming_the_signal_and_the_fix() -> None:
    plant = Plant()
    _bound_in(plant, plant.item("rack"), "a", "!!!", spares=("2",))
    (found,) = check_plc_names(plant.model())
    assert (found.code, found.severity) == (PLC_SIGNAL_NAME_TWICE, Severity.ERROR)
    assert "'!!!'" in found.message
    assert "a name with a letter or digit" in found.message


def test_one_signal_name_on_two_controllers_is_allowed() -> None:
    plant = Plant()
    _bound_in(plant, plant.item("rack-1"), "a", "Door")
    _bound_in(plant, plant.item("rack-2"), "b", "Door")
    assert check_plc_names(plant.model()) == ()


def test_a_spare_channels_name_is_no_signal_name_and_may_repeat() -> None:
    plant = Plant()
    rack = plant.item("rack")
    _bound_in(plant, rack, "a", "Door")
    _named_request(plant, "s1", "unused", signal=None)
    _named_request(plant, "s2", "unused", signal=None)
    assert check_plc_names(plant.model()) == ()


def test_a_signal_name_equal_to_a_spare_label_of_its_module_is_refused_naming_both_channels() -> None:
    plant = Plant()
    device = _bound_in(plant, plant.item("rack"), "a", "Door", spares=("Door",))
    (found,) = check_plc_names(plant.model())
    assert (found.code, found.severity) == (PLC_SIGNAL_NAME_TWICE, Severity.ERROR)
    assert f"channel {ref(_channel_of(plant.model(), device))} of module" in found.message
    assert "are all written as 'Door' for CDP" in found.message
    assert "rename one with .plc(signal, name)" in found.message


def test_two_spare_channels_with_one_label_in_a_module_are_refused() -> None:
    plant = Plant()
    _bound_in(plant, plant.item("rack"), "a", "X", spares=("Door", "Door"))
    (found,) = check_plc_names(plant.model())
    assert (found.code, found.severity) == (PLC_SIGNAL_NAME_TWICE, Severity.ERROR)
    assert "are all written as 'Door' for CDP" in found.message


def test_a_signal_name_equal_to_a_spare_label_of_another_module_is_allowed() -> None:
    plant = Plant()
    rack = plant.item("rack")
    _bound_in(plant, rack, "a", "X", spares=("Door",))
    _bound_in(plant, rack, "b", "Door")
    assert check_plc_names(plant.model()) == ()


def _signal_fn(plant: Plant, key: str, signal: Signal) -> tuple[Id[Function], Id[Port]]:
    """A non-PLC device with one `signal` function of `signal`, and its pin."""
    part = Part(
        id=make_id(Part, (key, "part")),
        key=(key, "part"),
        mpn=f"EXAMPLE-{key}",
        manufacturer="Example Co",
        description="Invented",
        category=PartCategory.GENERIC,
        class_code="G",
    )
    template = FunctionTemplate(
        id=make_id(FunctionTemplate, (key, "part", "sig")), key=(key, "part", "sig"), part=part.id, name="sig", kind=FunctionKind.SIGNAL
    )
    facet = SignalFacet(id=make_id(SignalFacet, (key, "signal")), key=(key, "signal"), subject=template.id, signal=signal)
    for record in (part, template, facet):
        plant.add(record)
    function = plant.function(plant.item(key, part=part.id), "sig", template=template.id)
    return function, plant.port(function, "1")


@pytest.mark.parametrize(
    ("other", "warns"),
    [(Signal.DI, False), (Signal.DO, True), (Signal.RELAY, True), (Signal.AI_CURRENT, True)],
    ids=["di", "do", "relay", "ai"],
)
def test_a_digital_output_wired_to_a_signal_function_warns_unless_it_is_a_di(other: Signal, *, warns: bool) -> None:
    plant = Plant()
    (out,) = make_channels(plant, "mod", None, (Signal.DO,))
    function, pin = _signal_fn(plant, "psu", other)
    plant.wire(plant.port(out, "1"), pin, key="w")
    found = check_signal_wiring(plant.model())
    assert [f.code for f in found] == ([SIGNAL_MISMATCH] if warns else [])
    if warns:
        assert found[0].severity is Severity.WARNING
        assert set(found[0].subjects) == {out, function}
        assert ref(out) in found[0].message
        assert ref(function) in found[0].message


def test_two_signal_function_outputs_on_one_net_warn_once() -> None:
    plant = Plant()
    (_, a), (_, b) = _signal_fn(plant, "a", Signal.DO), _signal_fn(plant, "b", Signal.DO)
    plant.wire(a, b, key="w")
    assert len(check_signal_wiring(plant.model())) == 1


def test_an_input_and_a_signal_function_never_listed_as_plc_channel() -> None:
    plant = Plant()
    function, _ = _signal_fn(plant, "psu", Signal.DI)
    assert function not in function_channels(plant.model())
    assert function_signals(plant.model()) == {function: Signal.DI}


def test_a_signal_name_equal_to_a_bare_digit_label_in_cdp_form_is_refused() -> None:
    """R4418: the label `7` is written `N_7`, so the signal name `N_7` of its module repeats it."""
    plant = Plant()
    _bound_in(plant, plant.item("rack"), "a", "N_7", spares=("7",))
    (found,) = check_plc_names(plant.model())
    assert (found.code, found.severity) == (PLC_SIGNAL_NAME_TWICE, Severity.ERROR)
    assert "are all written as 'N_7' for CDP" in found.message
