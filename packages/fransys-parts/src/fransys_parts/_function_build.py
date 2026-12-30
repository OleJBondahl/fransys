"""Build one `[[function]]` entry's records into a Draft: template, ports, links, facets."""

from dataclasses import dataclass

from fransys_model.elecdef import LinkKind, OutputKind, Signal
from fransys_model.kernel import Draft, Id, Origin, make_id
from fransys_model.layout import SymbolChoice
from fransys_model.vocab import (
    ConnectorFacet,
    Energy,
    FunctionKind,
    FunctionTemplate,
    InternalLink,
    Part,
    PlcChannelFacet,
    ProtectionType,
    SignalFacet,
    TerminalTemplate,
    WiringRow,
)

from . import _joins, _pole_facts, _port_connector, _ratings, _toml
from ._fields import CONDUCTOR_WORDS, REST_WORDS, SIDE_WORDS, connector_of, port_roles


@dataclass(frozen=True, slots=True)
class _PartContext:
    """A part's authoring key and id, threaded into its function builder."""

    key: tuple[str, ...]
    id: Id[Part]


def _protection_type(entry: _toml.Table) -> ProtectionType | None:
    table = entry.get("block")
    return ProtectionType(table["type"]) if type(table) is dict and "type" in table else None


def _add_function_template(
    draft: Draft,
    entry: _toml.Table,
    function_key: tuple[str, ...],
    part_id: Id[Part],
    origin: Origin,
) -> None:
    draft.add(
        FunctionTemplate(
            id=make_id(FunctionTemplate, function_key),
            key=function_key,
            part=part_id,
            name=entry["name"],
            kind=FunctionKind(entry["kind"]),
            protection_type=_protection_type(entry),
            energy=Energy(entry["energy"]) if "energy" in entry else None,
            box_side=entry.get("box_side"),
        ),
        origin=origin,
    )


def _add_ports(
    draft: Draft,
    entry: _toml.Table,
    function_key: tuple[str, ...],
    function_id: Id[FunctionTemplate],
    origin: Origin,
) -> dict[str, Id[TerminalTemplate]]:
    port_ids: dict[str, Id[TerminalTemplate]] = {}
    pole_pins = _pole_facts.pole_ports(entry)
    for port in entry["ports"]:
        port_key = (*function_key, "port", port["name"])
        port_id = make_id(TerminalTemplate, port_key)
        port_ids[port["name"]] = port_id
        connector, connector_pin = _port_connector.of_port(function_key[:-2], port)
        boundary, pin_role = port_roles(port["role"], entry)
        template = TerminalTemplate(
            id=port_id,
            key=port_key,
            function=function_id,
            name=port["name"],
            boundary=boundary,
            # model-0053: the part's own pin marking, when it differs from the name
            marking=port.get("marking"),
            pin_role=pin_role,
            side=SIDE_WORDS[port["side"]] if "side" in port else None,
            conductor_mark=CONDUCTOR_WORDS[port["conductor"]] if "conductor" in port else None,
            source_row=WiringRow(port["source_row"]) if "source_row" in port else None,
            clamping_units=port.get("clamping_units"),
            joins=_joins.target_id(function_key[:-2], port["joins"]) if "joins" in port else None,
            connector=connector,
            connector_pin=connector_pin,
        )
        draft.add(_pole_facts.with_facts(template, entry, pole_pins), origin=origin)
    return port_ids


def _add_links(
    draft: Draft,
    entry: _toml.Table,
    function_key: tuple[str, ...],
    port_ids: dict[str, Id[TerminalTemplate]],
    origin: Origin,
) -> None:
    for link in entry.get("links", ()):
        link_key = (*function_key, "link", link["a"], link["b"])
        draft.add(
            InternalLink(
                id=make_id(InternalLink, link_key),
                key=link_key,
                a=port_ids[link["a"]],
                b=port_ids[link["b"]],
                kind=LinkKind[link["kind"].upper()],
                closed_at_rest=REST_WORDS[link["rest"]] if "rest" in link else None,
            ),
            origin=origin,
        )


def _add_symbol_choice(
    draft: Draft,
    entry: _toml.Table,
    function_key: tuple[str, ...],
    function_id: Id[FunctionTemplate],
    origin: Origin,
) -> None:
    symbol = entry.get("symbol")
    if symbol is None:
        return
    port_map = {port["name"]: port["symbol_port"] for port in entry["ports"] if "symbol_port" in port and port["symbol_port"] != port["name"]}
    choice_key = (*function_key, "symbol_choice")
    draft.add(
        SymbolChoice(
            id=make_id(SymbolChoice, choice_key),
            key=choice_key,
            function=None,
            template=function_id,
            part=None,
            kind=None,
            symbol=symbol,
            port_map=frozendict(port_map),
        ),
        origin=origin,
    )


def _add_connector(
    draft: Draft,
    entry: _toml.Table,
    function_key: tuple[str, ...],
    function_id: Id[FunctionTemplate],
    origin: Origin,
) -> None:
    connector = entry.get("connector")
    if connector is None:
        return
    key = (*function_key, "connector")
    draft.add(
        ConnectorFacet(
            id=make_id(ConnectorFacet, key),
            key=key,
            subject=function_id,
            style=connector["style"],
            connector=connector_of(connector),
            marking=connector.get("marking"),
            mates=tuple(connector.get("mates", ())),
        ),
        origin=origin,
    )


def _add_plc_channel(
    draft: Draft,
    entry: _toml.Table,
    function_key: tuple[str, ...],
    function_id: Id[FunctionTemplate],
    origin: Origin,
) -> None:
    plc_channel = entry.get("plc_channel")
    if plc_channel is None:
        return
    key = (*function_key, "plc_channel")
    draft.add(
        PlcChannelFacet(
            id=make_id(PlcChannelFacet, key),
            key=key,
            subject=function_id,
            signal=Signal[plc_channel["signal"].upper()],
            channel=plc_channel["channel"],
        ),
        origin=origin,
    )


def _add_signal(draft: Draft, entry: _toml.Table, function_key: tuple[str, ...], function_id: Id[FunctionTemplate], origin: Origin) -> None:
    table = entry.get("signal")
    if table is None:
        return
    key = (*function_key, "signal")
    output = table.get("output")
    draft.add(
        SignalFacet(
            id=make_id(SignalFacet, key),
            key=key,
            subject=function_id,
            signal=Signal[table["signal"].upper()],
            output=None if output is None else OutputKind[output.upper()],
        ),
        origin=origin,
    )


def _origin(parsed: _toml.ParsedFile, index: int, *path: object) -> Origin:
    function_line = parsed.origins.get(("function", index), 1)
    line = parsed.origins.get(("function", index, *path), function_line)
    return Origin(file=parsed.path, line=line, note="")


def _build_function(draft: Draft, entry: _toml.Table, index: int, part: _PartContext, parsed: _toml.ParsedFile) -> None:
    origin = _origin(parsed, index)
    function_key = (*part.key, "function", entry["name"])
    function_id = make_id(FunctionTemplate, function_key)
    _add_function_template(draft, entry, function_key, part.id, origin)
    port_ids = _add_ports(draft, entry, function_key, function_id, origin)
    _add_links(draft, entry, function_key, port_ids, origin)
    _add_symbol_choice(draft, entry, function_key, function_id, origin)
    _add_connector(draft, entry, function_key, function_id, _origin(parsed, index, "connector"))
    _add_plc_channel(draft, entry, function_key, function_id, _origin(parsed, index, "plc_channel"))
    _add_signal(draft, entry, function_key, function_id, _origin(parsed, index, "signal"))
    table_origins = {table: _origin(parsed, index, table) for table in ("rating", "operating", "block")}
    _ratings.add_function_tables(draft, entry, function_id, function_key, table_origins)
