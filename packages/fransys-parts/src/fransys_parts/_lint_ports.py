"""Terminal and link checks of one `[[function]]` entry (`TERMINAL_*`, `LINK_*`, `SYMBOL_TERMINAL_*`)."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from . import _fields, _toml

if TYPE_CHECKING:
    from collections.abc import Callable

    from fransys_model.kernel import Finding


_TWO_PINS = 2


def check_ports(entry: _toml.Table, symbol: object, path: str, line: int) -> list[Finding]:
    ports = entry.get("ports")
    if type(ports) is not list:
        return []
    if len(ports) == 0:
        return [_toml.finding("FUNCTION_WITHOUT_TERMINALS", path, line, "function has no ports")]
    findings: list[Finding] = []
    names_seen: set[str] = set()
    findings.extend(_check_connector_symbol(entry, symbol, path, line))
    for port in ports:
        if type(port) is not dict:
            findings.append(_toml.finding("FIELD_TYPE", path, line, "port entry must be a table"))
            continue
        findings.extend(_fields.check_fields(port, _fields.PORT_FIELDS, path=path, line=line, table_name="port"))
        findings.extend(_check_port(port, symbol, names_seen, path, line))
        if entry.get("kind") == "terminal" and port.get("role") == "pe":
            text = f"terminal port {port.get('name')!r} has role 'pe', which makes its boundary generic"
            findings.append(_toml.finding("PE_ROLE_ON_TERMINAL", path, line, text))
    return findings


def _check_connector_symbol(entry: _toml.Table, symbol: object, path: str, line: int) -> list[Finding]:
    """`CONNECTOR_SYMBOL_NOT_ALLOWED`: a connector draws as a box, so its function takes no `symbol`."""
    if entry.get("kind") != "connector" or symbol is None:
        return []
    return [_toml.finding("CONNECTOR_SYMBOL_NOT_ALLOWED", path, line, "a connector function sets `symbol`; a connector draws as a box")]


def _check_port(port: _toml.Table, symbol: object, names_seen: set[str], path: str, line: int) -> list[Finding]:
    findings: list[Finding] = []
    name = port.get("name")
    if type(name) is str:
        if name in names_seen:
            findings.append(_toml.finding("TERMINAL_NAME_DUPLICATE", path, line, f"port name {name!r} repeats within this function"))
        names_seen.add(name)
    units = port.get("clamping_units")
    if type(units) is int and units < 1:
        text = f"port {name!r}: clamping_units must be 1 or more; omit the key for one"
        findings.append(_toml.finding("FIELD_TYPE", path, line, text))
    if "symbol_port" in port and type(symbol) is not str:
        findings.append(_toml.finding("SYMBOL_TERMINAL_WITHOUT_SYMBOL", path, line, f"port {name!r} has symbol_port with no function symbol"))
    return findings


def check_links(entry: _toml.Table, path: str, line: int) -> list[Finding]:
    links = entry.get("links", [])
    if type(links) is not list:
        return []
    ports = entry.get("ports")
    port_names = {p.get("name") for p in ports if type(p) is dict} if type(ports) is list else set()
    findings = _check_terminal_linked(entry.get("kind"), ports, links, path, line)
    scope = LinkScope(port_names, str, "function")
    for link in links:
        if type(link) is not dict:
            findings.append(_toml.finding("FIELD_TYPE", path, line, "link entry must be a table"))
            continue
        findings.extend(_fields.check_fields(link, _fields.LINK_FIELDS, path=path, line=line, table_name="link"))
        findings.extend(check_link(link, scope, path, line))
    return findings


def _check_terminal_linked(kind: object, ports: object, links: list[object], path: str, line: int) -> list[Finding]:
    """The two terminal link refusals: `TERMINAL_BLOCK_WITHOUT_LINK` (R5190) and `TERMINAL_BLOCK_LINK_SWITCHED` (R5198)."""
    if kind != "terminal":
        return []
    if any(type(link) is dict and link.get("kind") == "switched" for link in links):
        return [
            _toml.finding(
                "TERMINAL_BLOCK_LINK_SWITCHED", path, line, 'terminal with a `switched` link has no symbol: state kind = "conductive" or "protective"'
            )
        ]
    if links or type(ports) is not list or len(ports) != _TWO_PINS:
        return []
    a, b = (p.get("name") if type(p) is dict else None for p in ports)
    text = f'two-pin terminal with no link: add links = [{{ a = "{a}", b = "{b}", kind = "conductive" }}]'
    return [_toml.finding("TERMINAL_BLOCK_WITHOUT_LINK", path, line, text)]


@dataclass(frozen=True, slots=True)
class LinkScope:
    """What one link is checked against: the `known` end keys, how `end_key` keys an end, `owner` named in the message, the pairs `seen`.

    An end is keyed by its bare port name in a function, by a (function, port) pair at the part's top level.
    """

    known: set[object]
    end_key: Callable[[str], object]
    owner: str
    seen: set[frozenset[object]] = field(default_factory=set)
    function_of: Callable[[Any], object] | None = None  # top level: the function of an end; both ends in one is `LINK_SELF`


def check_link(link: _toml.Table, scope: LinkScope, path: str, line: int) -> list[Finding]:
    """`LINK_TERMINAL_UNKNOWN`, `LINK_SELF`, `LINK_DUPLICATE` of one link at either scope."""
    a, b = link.get("a"), link.get("b")
    if type(a) is not str or type(b) is not str:
        return []
    ends = scope.end_key(a), scope.end_key(b)
    if ends[0] not in scope.known or ends[1] not in scope.known:
        return [_toml.finding("LINK_TERMINAL_UNKNOWN", path, line, f"link ({a!r}, {b!r}) names a port this {scope.owner} lacks")]
    if ends[0] == ends[1]:
        return [_toml.finding("LINK_SELF", path, line, f"link joins port {a!r} to itself")]
    if scope.function_of is not None and scope.function_of(ends[0]) == scope.function_of(ends[1]):
        return [_toml.finding("LINK_SELF", path, line, f"link ({a!r}, {b!r}) joins ports of one function: state it in that function's `links`")]
    pair = frozenset(ends)
    if pair in scope.seen:
        return [_toml.finding("LINK_DUPLICATE", path, line, f"link ({a!r}, {b!r}) repeats")]
    scope.seen.add(pair)
    return []
