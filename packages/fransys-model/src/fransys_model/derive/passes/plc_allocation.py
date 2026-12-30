"""PLC channel allocation pass (design/connectivity.md and design/derive.md)."""

import dataclasses
from collections import deque
from typing import TYPE_CHECKING, Final

from fransys_kernel import require_origin
from fransys_model.derive.facts.plc_wiring import plc_requests, requested_signal
from fransys_model.derive.facts.roles import function_channels
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.derive.lookups import unit_chain
from fransys_model.derive.order import (
    ChannelTie,
    ModuleKey,
    functions_by_authoring_key,
    natural_key,
    plc_channel_tie,
    plc_module_key,
    plc_rack_key,
)
from fransys_model.derive.passes._plc_ambiguous import ambiguous_findings
from fransys_model.derive.passes._plc_contested import contested_findings
from fransys_model.derive.passes._plc_own import own_clashes, own_findings, own_settings
from fransys_model.derive.passes._plc_wired import (
    WiredPick,
    reaches_open_boundary,
    wired_requests,
)
from fransys_model.kernel import Finding, Model, evolve, findings_sorted, make_id
from fransys_model.vocab.codes import finding
from fransys_model.vocab.facets.plc import PlcBindingFacet, PlcRequestFacet
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import facets_of, functions, items

if TYPE_CHECKING:
    from fransys_model.elecdef import Signal
    from fransys_model.kernel import Id, Origin
    from fransys_model.vocab.core import Function, Unit
    from fransys_model.vocab.facets.plc import PlcChannelFacet

PLC_REQUEST_UNSERVABLE: Final[str] = "PLC_REQUEST_UNSERVABLE"

_NO_RACK: Final[ModuleKey] = ((0, 0), natural_key(""), ())

type _Order = tuple[ModuleKey, ModuleKey, ChannelTie]


def _ranked(model: Model) -> list[tuple[Function, PlcChannelFacet]]:
    """Every channel function with its facts, in the one global serving order.

    The order is `plc_rack_key`, `plc_module_key`, `plc_channel_tie`.
    No designation is read; `_channels` cuts it into one queue per (unit, signal).
    """
    modules = items(model)
    ranked: list[tuple[_Order, Function, PlcChannelFacet]] = []
    for function_id, facet in function_channels(model).items():
        function = functions(model)[function_id]
        module = modules[function.item]
        rack = _NO_RACK if module.parent is None else plc_rack_key(modules[module.parent])
        order = (rack, plc_module_key(module), plc_channel_tie(facet.channel, function))
        ranked.append((order, function, facet))
    return [(function, facet) for _, function, facet in sorted(ranked, key=lambda r: r[0])]


def _channels(model: Model, ranked: list[tuple[Function, PlcChannelFacet]]) -> dict[tuple[Id[Unit] | None, Signal], list[Function]]:
    """`ranked` cut into channel functions by (unit, signal), each list in serving order.

    A channel's unit is its module item's `Item.unit`; a unit declares a signal when a key with
    it exists here (a module in a nested unit counts for that unit only).
    """
    channels: dict[tuple[Id[Unit] | None, Signal], list[Function]] = {}
    for function, facet in ranked:
        channels.setdefault((item_unit(model, function.item), facet.signal), []).append(function)
    return channels


def _serving(
    model: Model,
    unit: Id[Unit] | None,
    signal: Signal,
    channels: dict[tuple[Id[Unit] | None, Signal], list[Function]],
) -> tuple[Id[Unit] | None, Signal]:
    """The first unit of `unit`'s chain (it, its parents, the top level) that declares `signal`.

    Falls back to `unit`'s own key when none does, so the request is unservable.
    """
    links = [] if unit is None else unit_chain(model, unit)
    key = next(((link, signal) for link in (*links, None) if (link, signal) in channels), None)
    return (unit, signal) if key is None else key


def _unservable(function: Function, request: PlcRequestFacet, *, declared: bool) -> Finding:
    cause = (
        f"but its unit declares no {requested_signal(request).name.lower()} channel"
        if not declared
        else f"but every {requested_signal(request).name.lower()} channel of its unit is taken"
    )
    return finding(
        PLC_REQUEST_UNSERVABLE,
        (request.id, function.id),
        f"{ref(function)} asks for {requested_signal(request).name.lower()} as {request.signal_name!r}, {cause}",
    )


def _requests(model: Model) -> list[PlcRequestFacet]:
    """Every request in serving order: by the requesting Function.key, which is unique."""
    requests = plc_requests(model)
    return [requests[function] for function in functions_by_authoring_key(model, requests)]


def _bound_subjects(model: Model) -> set[Id[Function]]:
    """The functions that already carry a `plc_binding`."""
    return {binding.subject for binding in facets_of(model, PlcBindingFacet).values()}


def _serve_one(
    model: Model,
    request: PlcRequestFacet,
    pick: WiredPick,
    channels: dict[tuple[Id[Unit] | None, Signal], list[Function]],
    free: dict[tuple[Id[Unit] | None, Signal], deque[Function]],
) -> tuple[PlcBindingFacet | None, Finding | None]:
    """The binding of `request` (wired, else the first free channel of its serving unit) or its finding."""
    function = functions(model)[request.subject]
    channel = pick.bound.get(request.subject)
    if channel is None:
        queue = _serving(model, item_unit(model, function.item), requested_signal(request), channels)
        available = free.get(queue)
        if not available:
            declared = queue in channels
            unservable = declared or not reaches_open_boundary(model, function)
            return None, _unservable(function, request, declared=declared) if unservable else None
        channel = available.popleft().id
    key = (*function.key, "plc_binding")
    return PlcBindingFacet(id=make_id(PlcBindingFacet, key), key=key, subject=function.id, channel=channel), None


def _serve(
    model: Model,
    requests: list[PlcRequestFacet],
    pick: WiredPick,
    channels: dict[tuple[Id[Unit] | None, Signal], list[Function]],
    taken: set[Id[Function]],
) -> tuple[list[PlcBindingFacet], list[Finding], dict[Id[PlcBindingFacet], Origin]]:
    """The bindings, the unservable findings and the bindings' origins, in request order."""
    free = {key: deque(function for function in queue if function.id not in taken) for key, queue in channels.items()}
    skip = _bound_subjects(model) | set(pick.unbound)
    served: list[PlcBindingFacet] = []
    findings: list[Finding] = []
    origins: dict[Id[PlcBindingFacet], Origin] = {}
    for request in requests:
        if request.subject in skip:
            continue
        binding, unservable = _serve_one(model, request, pick, channels, free)
        if unservable is not None:
            findings.append(unservable)
        if binding is not None:
            served.append(binding)
            origins[binding.id] = require_origin(model.origins, request.id)
    return served, findings, origins


def _bound(model: Model, served: list[PlcBindingFacet], origins: dict[Id[PlcBindingFacet], Origin]) -> Model:
    """`model` with `served` put, each carrying its request's origin."""
    evolved = evolve(model, put=served, origin=origins[served[0].id])
    return dataclasses.replace(evolved, origins=frozendict({**evolved.origins, **origins}))


def allocate_plc(model: Model) -> tuple[Model, tuple[Finding, ...]]:
    """Bind every `plc_request` facet to a free channel of matching `Signal`.

    Wiring first: a request whose ports share a physical net with channel functions binds to the
    one channel the wiring narrows to; several bind none (`PLC_REQUEST_AMBIGUOUS`). A
    request the wiring gives no free channel is served by the first unit on their chain (item's unit,
    then each `Unit.parent`, top level last) that declares a channel of their signal type, from one
    free queue per (unit, signal type). Siblings never share and nothing reaches downward. If that unit's channels are all taken,
    or the chain declares none, the request gets `PLC_REQUEST_UNSERVABLE` with no fall-through.
    Requests serve by `(requesting Function.key, Function.id)`, channels by `(rack
    Item.key, module position, module Item.key, plc_channel.channel, Function.id)`. A request
    already carrying a `plc_binding` is skipped. Returns the model with one `plc_binding` per
    request served and one finding per request left (`PLC_CHANNEL_CONTESTED` once per channel wired
    to two or more kind-matched requests, which bind nothing); a model with nothing to bind comes
    back as the same object.
    """
    bindings = facets_of(model, PlcBindingFacet)
    own = own_settings(model)
    clashes = own_clashes(model, _requests(model), own)
    requests = [request for request in _requests(model) if request.subject not in clashes]
    ranked = _ranked(model)
    existing = {binding.channel for binding in bindings.values()}
    pick = wired_requests(
        model,
        requests,
        skip=_bound_subjects(model),
        taken=existing,
        ranked={function.id: (place, facts) for place, (function, facts) in enumerate(ranked)},
    )
    channels = _channels(model, ranked)
    taken = existing | own | set(pick.bound.values()) | set(pick.contested)
    served, unservable, origins = _serve(model, requests, pick, channels, taken)
    findings = [
        *own_findings(model, clashes),
        *ambiguous_findings(model, requests, pick.ambiguous),
        *contested_findings(model, pick.contested),
        *unservable,
    ]
    ordered = findings_sorted(findings)
    if not served:
        return model, ordered
    return _bound(model, served, origins), ordered
