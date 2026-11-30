"""Validators: PLC bindings match the requested signal and the wiring (facets.md).

The file holds the PLC checks: `check_plc` (signal type), `check_plc_wiring` (decision
model-0068, the wiring is the truth) and `check_signal_wiring` (a digital output into a non-input).
"""

from typing import TYPE_CHECKING, Final

from fransys_model.checks._finding import ordered
from fransys_model.derive.facts.cdp_names import cdp_name_repeats, cdp_names_empty
from fransys_model.derive.facts.plc_wiring import binding_wiring, plc_requests, request_functions, requested_signal, signal_mismatches
from fransys_model.derive.facts.roles import function_channel, function_signals
from fransys_model.kernel import Finding, natural_join
from fransys_model.vocab.codes import finding
from fransys_model.vocab.facets.plc import PlcBindingFacet
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import facets_of, functions

if TYPE_CHECKING:
    from collections.abc import Collection

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab.core import Function

PLC_BINDING_SIGNAL_MISMATCH: Final[str] = "PLC_BINDING_SIGNAL_MISMATCH"
PLC_BINDING_WIRING_MISMATCH: Final[str] = "PLC_BINDING_WIRING_MISMATCH"
PLC_SIGNAL_NAME_TWICE: Final[str] = "PLC_SIGNAL_NAME_TWICE"
SIGNAL_MISMATCH: Final[str] = "SIGNAL_MISMATCH"


def check_plc(model: Model) -> tuple[Finding, ...]:
    """Check every `plc_binding`'s channel has the signal type its `plc_request` asked for.

    `PLC_BINDING_SIGNAL_MISMATCH` (`ERROR`): channel's `plc_channel` signal differs or is absent.
    Subjects: binding, request function, channel function; sorted by `(code, subjects, message)`.
    """
    requests = plc_requests(model)
    found: list[Finding] = []
    for binding in facets_of(model, PlcBindingFacet).values():
        request = requests.get(binding.subject)
        if request is None:
            continue
        channel = function_channel(model, binding.channel)
        if channel is not None and channel.signal is requested_signal(request):
            continue
        offered, other = (
            ("is not declared a channel", "a declared channel")
            if channel is None
            else (f"is {channel.signal.name.lower()}", channel.signal.name.lower())
        )
        message = (
            f"{ref(binding.subject)} asks for {requested_signal(request).name.lower()} "
            f"but its channel {ref(binding.channel)} {offered}: rewire it to a "
            f"{requested_signal(request).name.lower()} channel, or ask for {other}"
        )
        subjects = (binding.id, binding.subject, binding.channel)
        found.append(finding(PLC_BINDING_SIGNAL_MISMATCH, subjects, message))
    return ordered(found)


def check_plc_wiring(model: Model) -> tuple[Finding, ...]:
    """Check every `plc_binding` agrees with what is wired to its request and channel.

    `PLC_BINDING_WIRING_MISMATCH` (`ERROR`): request or channel wired to others than the bound one.
    Subjects: binding, request, channel; sorted by `(code, subjects, message)`.
    """
    requests = request_functions(model)
    found = [
        item for binding in facets_of(model, PlcBindingFacet).values() if binding.subject in requests for item in _binding_findings(model, binding)
    ]
    return ordered(found)


def _binding_findings(model: Model, binding: PlcBindingFacet) -> list[Finding]:
    """The 0 to 2 findings of one binding whose function carries a `plc_request`."""
    request, channel = binding.subject, binding.channel
    request_side, channel_side = binding_wiring(model, binding)
    subjects = (binding.id, request, channel)
    messages: list[str] = []
    if request_side and channel not in request_side:
        messages.append(f"{ref(request)} is wired to channel {_refs(request_side)} but bound to channel {ref(channel)}")
    if channel_side and request not in channel_side:
        messages.append(f"channel {ref(channel)} is wired to {_refs(channel_side)} but bound to request {ref(request)}")
    return [finding(PLC_BINDING_WIRING_MISMATCH, subjects, m) for m in messages]


def _refs(wired: Collection[Id[Function]]) -> str:
    """The references to several functions, sorted and joined with `, `."""
    return natural_join(ref(function) for function in wired)


def check_plc_names(model: Model) -> tuple[Finding, ...]:
    """Check the CDP names the WAGO export writes for the channels of a module differ (WAGO-CDP, R1820, R3423, R3658).

    `PLC_SIGNAL_NAME_TWICE` (`ERROR`): channels of one module, spares and bound devices together, written under one name; the
    bound devices of one controller (the rack) with one CDP name, or a bound signal name CDP reads as empty (R3684), count too.
    """
    all_functions = functions(model)
    found = [
        finding(
            PLC_SIGNAL_NAME_TWICE,
            (channel,),
            f"channel {ref(channel)} has the signal name {name!r}, which CDP reads as empty; give the signal a name with a letter or digit",
        )
        for name, channel in cdp_names_empty(model)
    ]
    for name, channels in cdp_name_repeats(model):
        where = natural_join(f"channel {ref(c)} of module {ref(all_functions[c].item)}" for c in channels)
        found.append(finding(PLC_SIGNAL_NAME_TWICE, channels, f"{where} are all written as {name!r} for CDP; rename one with .plc(signal, name)"))
    return ordered(found)


def check_signal_wiring(model: Model) -> tuple[Finding, ...]:
    """`SIGNAL_MISMATCH` (`WARNING`): a digital output signal function wired to one that is not a DI (R3837).

    Subjects: the output, then the other function; sorted by `(code, subjects, message)`.
    """
    signals = function_signals(model)
    found = [
        finding(
            SIGNAL_MISMATCH,
            (function, other),
            f"{ref(function)} is a {signals[function].name.lower()} output wired to {ref(other)}, which is {signals[other].name.lower()}, "
            f"not a di input: wire the output to a di input, or state the right signal in the part's [function.signal]",
        )
        for function, other in signal_mismatches(model)
    ]
    return ordered(found)
