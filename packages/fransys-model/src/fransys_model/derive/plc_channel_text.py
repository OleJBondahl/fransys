"""The one printed text of a PLC channel: the pins the PLC list prints for it (`-A2:5, -A2:6`)."""

lazy from collections.abc import Mapping

from fransys_model.derive.designation import port_designation
from fransys_model.derive.facts.roles import function_channels
from fransys_model.derive.facts.same_pin import same_pin
from fransys_model.derive.indexes import Indexes, build_indexes
from fransys_model.derive.order import natural_key
from fransys_model.vocab.tables import terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function, Terminal, Unit

__all__ = ["channel_label", "channel_pin_designations", "channel_requester", "plc_channel_text"]


def channel_pin_designations(
    model: Model, idx: Indexes, function: Id[Function], unit: Id[Unit] | None = None
) -> tuple[tuple[Id[Terminal], str], ...]:
    """Each pin of `function` with its printed designation, in the PLC list's pin order: that of the port of the pin that carries its wire."""
    pins = sorted(idx.ports_by_function.get(function, ()), key=lambda p: natural_key(terminals(model)[p].name))
    carriers = (next((each for each in same_pin(model, port) if each in idx.conductors_by_port), port) for port in pins)
    return tuple((port, port_designation(model, carrier, unit=unit)) for port, carrier in zip(pins, carriers, strict=True))


def channel_label(model: Model, idx: Indexes, function: Id[Function]) -> str:
    """The raw name of the channel's first pin in natural order: the text the drawing prints for it, the channel's name (R4418)."""
    return terminals(model)[channel_pin_designations(model, idx, function)[0][0]].name


def channel_requester(devices: Mapping[Id[Function], Id[Function]], function: Id[Function]) -> Id[Function]:
    """The function whose `plc_request` serves channel `function`: its bound device, else the channel's own (R1824)."""
    return devices.get(function, function)


def plc_channel_text(model: Model, function: Id[Function]) -> str | None:
    """Channel `function`'s pins in list order, joined by ", "; `None` if it is no PLC channel."""
    if function not in function_channels(model):
        return None
    pins = channel_pin_designations(model, build_indexes(model), function)
    return ", ".join(text for _, text in pins) or None
